variable "aws_region" {
  description = "AWS region to deploy resources into"
  type        = string
  default     = "us-east-1"
}

variable "eks_role_arn" {
  description = "IAM Role ARN that the EKS cluster assumes"
  type        = string
}

variable "eks_subnet_ids" {
  description = "List of VPC subnet IDs for the EKS cluster"
  type        = list(string)

  validation {
    condition     = length(distinct(var.eks_subnet_ids)) >= 2
    error_message = "At least two distinct subnet IDs are required; verify separate availability zones."
  }
}

variable "cluster_name" {
  description = "Name of the EKS cluster"
  type        = string
  default     = "autoguard-eks"
}

variable "ecr_repository_name" {
  description = "Name of the ECR repository for AutoGuard images"
  type        = string
  default     = "autoguard-ai"
}

variable "environment" {
  description = "Deployment environment (dev / staging / prod)"
  type        = string
  default     = "staging"
}

variable "eks_node_role_arn" {
  description = "Existing least-privilege IAM role ARN for EKS managed worker nodes"
  type        = string
}

variable "node_instance_types" {
  description = "CPU worker instance types; confirm availability and cost before applying"
  type        = list(string)
  default     = ["m6i.large"]

  validation {
    condition     = length(var.node_instance_types) > 0
    error_message = "At least one worker instance type is required."
  }
}

variable "node_min_size" {
  description = "Minimum worker count"
  type        = number
  default     = 2

  validation {
    condition     = var.node_min_size >= 1 && floor(var.node_min_size) == var.node_min_size
    error_message = "Minimum worker count must be a positive integer."
  }
}

variable "node_desired_size" {
  description = "Initial worker count"
  type        = number
  default     = 2

  validation {
    condition     = var.node_desired_size >= 1 && floor(var.node_desired_size) == var.node_desired_size
    error_message = "Desired worker count must be a positive integer."
  }
}

variable "node_max_size" {
  description = "Maximum worker count"
  type        = number
  default     = 4

  validation {
    condition     = var.node_max_size >= 1 && floor(var.node_max_size) == var.node_max_size
    error_message = "Maximum worker count must be a positive integer."
  }
}
