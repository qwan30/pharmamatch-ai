resource "google_compute_global_address" "private_services" {
  project       = var.project_id
  name          = local.name
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.private.id
}
resource "google_service_networking_connection" "private_services" {
  network                 = google_compute_network.private.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_services.name]
}
resource "google_sql_database_instance" "primary" {
  project             = var.project_id
  name                = local.name
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = !local.demo
  settings {
    tier                  = local.demo ? "db-custom-1-3840" : "db-custom-2-7680"
    availability_type     = local.demo ? "ZONAL" : "REGIONAL"
    disk_type             = "PD_SSD"
    disk_autoresize       = true
    disk_autoresize_limit = 100
    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
    }
    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.private.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }
    database_flags {
      name  = "log_min_duration_statement"
      value = "1000"
    }
  }
  depends_on = [google_service_networking_connection.private_services]
}
resource "google_sql_database" "workspace" {
  project  = var.project_id
  name     = "pharmamatch"
  instance = google_sql_database_instance.primary.name
}
resource "google_redis_instance" "services" {
  for_each                = toset(["cache", "broker"])
  name                    = "${local.name}-${each.key}"
  project                 = var.project_id
  region                  = var.region
  tier                    = local.demo ? "BASIC" : "STANDARD_HA"
  memory_size_gb          = 1
  redis_version           = "REDIS_7_2"
  authorized_network      = google_compute_network.private.id
  connect_mode            = "PRIVATE_SERVICE_ACCESS"
  auth_enabled            = true
  transit_encryption_mode = "SERVER_AUTHENTICATION"
  redis_configs           = { maxmemory-policy = each.key == "broker" ? "noeviction" : "allkeys-lru" }
  depends_on              = [google_service_networking_connection.private_services]
}
resource "google_storage_bucket" "storage" {
  for_each                    = toset(["backups", "artifacts"])
  project                     = var.project_id
  name                        = "${var.project_id}-${local.name}-${each.key}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  versioning { enabled = true }
  lifecycle_rule {
    action { type = "Delete" }
    condition {
      days_since_noncurrent_time = 30
    }
  }
  depends_on = [google_project_service.apis]
}
resource "google_artifact_registry_repository" "images" {
  project       = var.project_id
  location      = var.region
  repository_id = local.name
  format        = "DOCKER"
  docker_config { immutable_tags = true }
  depends_on = [google_project_service.apis]
}
resource "google_secret_manager_secret" "settings" {
  for_each  = toset(["pm-migration", "pm-core", "pm-oidc", "pm-workload", "pm-queue", "pm-retrieval"])
  secret_id = "${var.environment}-${each.key}"
  project   = var.project_id
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

