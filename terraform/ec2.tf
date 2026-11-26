# Latest Ubuntu 22.04 LTS AMI from Canonical
data "aws_ami" "ubuntu" {
  count       = var.create_ec2 ? 1 : 0
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_key_pair" "this" {
  count      = var.create_ec2 ? 1 : 0
  key_name   = "${var.project_name}-key"
  public_key = var.ec2_public_key

  lifecycle {
    precondition {
      condition     = length(var.ec2_public_key) > 0
      error_message = "Set ec2_public_key in terraform.tfvars (cat ~/.ssh/id_ed25519.pub)."
    }
  }
}

resource "aws_security_group" "server" {
  count       = var.create_ec2 ? 1 : 0
  name        = "${var.project_name}-server"
  description = "Flappy Bird server"
  vpc_id      = module.vpc.vpc_id

  ingress {
    description = "SSH"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.allowed_ssh_cidr]
  }

  ingress {
    description = "Game (frontend)"
    from_port   = 3000
    to_port     = 3000
    protocol    = "tcp"
    cidr_blocks = [var.allowed_web_cidr]
  }

  ingress {
    description = "API (backend)"
    from_port   = 5000
    to_port     = 5000
    protocol    = "tcp"
    cidr_blocks = [var.allowed_web_cidr]
  }

  ingress {
    description = "Grafana"
    from_port   = 3001
    to_port     = 3001
    protocol    = "tcp"
    cidr_blocks = [var.allowed_web_cidr]
  }

  ingress {
    description = "Prometheus"
    from_port   = 9090
    to_port     = 9090
    protocol    = "tcp"
    cidr_blocks = [var.allowed_web_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "server" {
  count                  = var.create_ec2 ? 1 : 0
  ami                    = data.aws_ami.ubuntu[0].id
  instance_type          = var.ec2_instance_type
  subnet_id              = module.vpc.public_subnets[0]
  vpc_security_group_ids = [aws_security_group.server[0].id]
  key_name               = aws_key_pair.this[0].key_name

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
    encrypted   = true
  }

  metadata_options {
    http_tokens = "required" # IMDSv2 only
  }

  tags = {
    Name = "${var.project_name}-server"
  }
}

resource "aws_eip" "server" {
  count    = var.create_ec2 ? 1 : 0
  instance = aws_instance.server[0].id
  domain   = "vpc"
}
