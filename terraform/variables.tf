variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Prefix used for resource names and tags"
  type        = string
  default     = "flappy-bird"
}

variable "vpc_cidr" {
  description = "CIDR block of the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "create_ec2" {
  description = "Create a single EC2 server for the Docker Compose deployment"
  type        = bool
  default     = true
}

variable "create_eks" {
  description = "Create an EKS cluster (costs money: control plane + nodes). Destroy when done."
  type        = bool
  default     = false
}

# ---- EC2 ----
variable "ec2_instance_type" {
  description = "EC2 instance type (t3.micro is free-tier eligible in many accounts; t3.small is more comfortable)"
  type        = string
  default     = "t3.small"
}

variable "ec2_public_key" {
  description = "Contents of your SSH public key (e.g. the output of: cat ~/.ssh/id_ed25519.pub)"
  type        = string
  default     = ""
}

variable "allowed_ssh_cidr" {
  description = "CIDR allowed to SSH to the server. Use your own IP, e.g. 203.0.113.10/32"
  type        = string
  default     = "0.0.0.0/0"
}

variable "allowed_web_cidr" {
  description = "CIDR allowed to reach the game (port 3000), API (5000), Grafana (3001) and Prometheus (9090)"
  type        = string
  default     = "0.0.0.0/0"
}

# ---- EKS ----
variable "eks_cluster_version" {
  description = "Kubernetes version for EKS"
  type        = string
  default     = "1.30"
}

variable "eks_node_instance_type" {
  description = "Instance type of the EKS worker nodes"
  type        = string
  default     = "t3.medium"
}

variable "eks_node_count" {
  description = "Number of EKS worker nodes"
  type        = number
  default     = 2
}
