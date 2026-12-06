provider "aws" {
  region = var.aws_region
}

locals {
  tags = {
    Environment = var.environment
    Project     = "autoguard-ai"
  }
}

resource "aws_ecr_repository" "autoguard" {
  name                 = var.ecr_repository_name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = local.tags
}

resource "aws_eks_cluster" "autoguard_cluster" {
  name     = var.cluster_name
  role_arn = var.eks_role_arn

  vpc_config {
    subnet_ids              = var.eks_subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = false
  }

  enabled_cluster_log_types = ["api", "audit", "authenticator", "controllerManager", "scheduler"]

  tags = local.tags
}

resource "aws_eks_node_group" "api" {
  cluster_name    = aws_eks_cluster.autoguard_cluster.name
  node_group_name = "autoguard-api"
  node_role_arn   = var.eks_node_role_arn
  subnet_ids      = var.eks_subnet_ids
  instance_types  = var.node_instance_types
  capacity_type   = "ON_DEMAND"
  disk_size       = 30

  scaling_config {
    min_size     = var.node_min_size
    desired_size = var.node_desired_size
    max_size     = var.node_max_size
  }

  update_config {
    max_unavailable = 1
  }

  lifecycle {
    precondition {
      condition     = var.node_min_size <= var.node_desired_size && var.node_desired_size <= var.node_max_size
      error_message = "Node capacity must satisfy min <= desired <= max."
    }
  }

  tags = local.tags
}
