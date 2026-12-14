terraform {
  required_version = "~> 1.9.8"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "6.50.0"
    }
  }
}
variable "project_id" { type = string }
variable "region" { type = string }
variable "zone" { type = string }
variable "admin_cidr" { type = string }
variable "billing_account" { type = string }
variable "monthly_budget_usd" { type = number }
provider "google" {
  project = var.project_id
  region  = var.region
}
module "platform" {
  source             = "../.."
  environment        = "production-demo"
  project_id         = var.project_id
  region             = var.region
  zone               = var.zone
  admin_cidr         = var.admin_cidr
  billing_account    = var.billing_account
  monthly_budget_usd = var.monthly_budget_usd
}
output "cluster" { value = module.platform.cluster }
