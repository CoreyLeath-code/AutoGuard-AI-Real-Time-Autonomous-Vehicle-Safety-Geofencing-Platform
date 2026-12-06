# Provider mocking does not create AWS resources or require AWS credentials.
mock_provider "aws" {}

variables {
  eks_role_arn      = "arn:aws:iam::123456789012:role/synthetic-eks"
  eks_node_role_arn = "arn:aws:iam::123456789012:role/synthetic-nodes"
  eks_subnet_ids    = ["subnet-0123456789abcdef0", "subnet-0123456789abcdef1"]
}

run "staging_contract" {
  command = plan

  assert {
    condition     = aws_ecr_repository.autoguard.image_tag_mutability == "IMMUTABLE" && aws_ecr_repository.autoguard.image_scanning_configuration[0].scan_on_push
    error_message = "ECR images must use immutable tags and scan on push."
  }

  assert {
    condition     = aws_eks_cluster.autoguard_cluster.vpc_config[0].endpoint_private_access && !aws_eks_cluster.autoguard_cluster.vpc_config[0].endpoint_public_access
    error_message = "EKS control plane must be private."
  }

  assert {
    condition     = contains(aws_eks_cluster.autoguard_cluster.enabled_cluster_log_types, "audit")
    error_message = "EKS audit logging must be enabled."
  }

  assert {
    condition     = aws_eks_node_group.api.scaling_config[0].min_size == 2 && aws_eks_node_group.api.scaling_config[0].max_size == 4
    error_message = "Default staging worker bounds must be 2 to 4."
  }
}

run "invalid_capacity" {
  command = plan
  variables {
    node_desired_size = 5
  }
  expect_failures = [aws_eks_node_group.api]
}

run "invalid_subnets" {
  command = plan
  variables {
    eks_subnet_ids = ["subnet-0123456789abcdef0"]
  }
  expect_failures = [var.eks_subnet_ids]
}
