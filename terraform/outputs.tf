output "server_public_ip" {
  description = "Public IP of the EC2 server (use it in ansible/inventory.ini)"
  value       = var.create_ec2 ? aws_eip.server[0].public_ip : null
}

output "ssh_command" {
  description = "SSH command for the EC2 server"
  value       = var.create_ec2 ? "ssh ubuntu@${aws_eip.server[0].public_ip}" : null
}

output "game_url" {
  description = "Game URL once the app is deployed with Docker Compose"
  value       = var.create_ec2 ? "http://${aws_eip.server[0].public_ip}:3000" : null
}

output "eks_cluster_name" {
  description = "EKS cluster name"
  value       = var.create_eks ? module.eks[0].cluster_name : null
}

output "eks_kubeconfig_command" {
  description = "Run this to point kubectl at the EKS cluster"
  value       = var.create_eks ? "aws eks update-kubeconfig --region ${var.aws_region} --name ${module.eks[0].cluster_name}" : null
}
