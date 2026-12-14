variable "project_id" { type = string }
variable "region" { type = string }
variable "zone" { type = string }
variable "billing_account" { type = string }
variable "monthly_budget_usd" {
  type = number
  validation {
    condition     = var.monthly_budget_usd > 0 && floor(var.monthly_budget_usd) == var.monthly_budget_usd
    error_message = "Supply a positive budget in whole US dollars."
  }
}
variable "environment" {
  type = string
  validation {
    condition     = contains(["production-demo", "staging"], var.environment)
    error_message = "Use an isolated staging or production-demo project."
  }
}
variable "admin_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && try(tonumber(split("/", var.admin_cidr)[1]) >= 24, false)
    error_message = "Restrict cluster administration to a trusted IPv4 /24 or smaller network."
  }
}
locals {
  name = "pm-${var.environment}"
  demo = var.environment == "production-demo"
}
data "google_project" "current" { project_id = var.project_id }
resource "google_project_service" "apis" {
  for_each           = toset(["compute", "container", "artifactregistry", "sqladmin", "servicenetworking", "secretmanager", "redis", "monitoring", "logging", "billingbudgets", "iam", "storage"])
  project            = var.project_id
  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false
}
resource "google_billing_budget" "platform" {
  billing_account = var.billing_account
  display_name    = local.name
  budget_filter { projects = ["projects/${data.google_project.current.number}"] }
  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }
  dynamic "threshold_rules" {
    for_each = [0.5, 0.8, 1]
    content { threshold_percent = threshold_rules.value }
  }
  depends_on = [google_project_service.apis]
}
resource "google_compute_network" "private" {
  project                 = var.project_id
  name                    = local.name
  auto_create_subnetworks = false
  depends_on              = [google_project_service.apis]
}
resource "google_compute_subnetwork" "nodes" {
  project                  = var.project_id
  name                     = local.name
  region                   = var.region
  network                  = google_compute_network.private.id
  ip_cidr_range            = "10.30.0.0/20"
  private_ip_google_access = true
  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "10.32.0.0/16"
  }
  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = "10.34.0.0/20"
  }
  log_config { flow_sampling = 0.5 }
}
resource "google_compute_router" "egress" {
  name    = local.name
  project = var.project_id
  region  = var.region
  network = google_compute_network.private.id
}
resource "google_compute_router_nat" "egress" {
  name                               = local.name
  project                            = var.project_id
  region                             = var.region
  router                             = google_compute_router.egress.name
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "LIST_OF_SUBNETWORKS"
  subnetwork {
    name                    = google_compute_subnetwork.nodes.id
    source_ip_ranges_to_nat = ["ALL_IP_RANGES"]
  }
}
resource "google_service_account" "nodes" {
  project    = var.project_id
  account_id = "${local.name}-nodes"
  depends_on = [google_project_service.apis]
}
resource "google_project_iam_member" "node_access" {
  for_each = toset(["roles/container.defaultNodeServiceAccount", "roles/artifactregistry.reader"])
  project  = var.project_id
  role     = each.key
  member   = "serviceAccount:${google_service_account.nodes.email}"
}
resource "google_container_cluster" "platform" {
  name                  = local.name
  project               = var.project_id
  location              = local.demo ? var.zone : var.region
  network               = google_compute_network.private.id
  subnetwork            = google_compute_subnetwork.nodes.id
  initial_node_count    = 1
  deletion_protection   = !local.demo
  enable_shielded_nodes = true
  datapath_provider     = "ADVANCED_DATAPATH"
  logging_service       = "logging.googleapis.com/kubernetes"
  monitoring_service    = "monitoring.googleapis.com/kubernetes"
  release_channel { channel = "REGULAR" }
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }
  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.admin_cidr
      display_name = "trusted-operator"
    }
  }
  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }
  workload_identity_config { workload_pool = "${var.project_id}.svc.id.goog" }
  node_config {
    machine_type    = "e2-standard-4"
    disk_type       = "pd-balanced"
    disk_size_gb    = 50
    service_account = google_service_account.nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    metadata        = { disable-legacy-endpoints = "true" }
    workload_metadata_config { mode = "GKE_METADATA" }
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
  }
  depends_on = [google_project_iam_member.node_access, google_compute_router_nat.egress]
}
output "cluster" { value = google_container_cluster.platform.name }
