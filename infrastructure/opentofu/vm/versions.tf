terraform {
  required_providers {
    external = {
      source  = "hashicorp/external"
      version = "~> 2.3"
    }
    proxmox = {
      source  = "telmate/proxmox"
      version = "3.0.2-rc10"
    }
    doppler = {
      source  = "DopplerHQ/doppler"
      version = "1.25.0"
    }
  }
  required_version = ">=1.3.0"
}
