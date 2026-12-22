variable "tenancy_ocid" {
  description = "OCID of the tenancy (root compartment)"
  type        = string
}

variable "my_ip" {
  description = "Your public IP, the only one allowed to SSH in"
  type        = string
}

variable "ssh_public_key_path" {
  description = "Public SSH key put on the servers"
  type        = string
  default     = "~/.ssh/patchpilot_oci.pub"
}

variable "node_count" {
  description = "How many servers to create"
  type        = number
  default     = 1
}