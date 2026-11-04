terraform {
  required_version = "~> 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.71"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.7"
    }
  }

  # Please update the bucket name to the one created by the bootstrap project
  backend "s3" {
    bucket = "terraform-state-bucket-3517e72f-9d72-c38f-b9c6-6a025a99c78b"
    key    = "csv-analyzer-microvm/terraform.tfstate"
    region = "eu-central-1"
  }
}

provider "aws" {
  region = "eu-central-1"
  default_tags {
    tags = {
      ManagedBy = "OpenTofu"
      Project   = "csv-analyzer-microvm"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
data "aws_partition" "current" {}
