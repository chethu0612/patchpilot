output "node_public_ips" {
  value = oci_core_instance.node[*].public_ip
}

output "ssh_commands" {
  value = [for ip in oci_core_instance.node[*].public_ip : "ssh -i ~/.ssh/patchpilot_oci ubuntu@${ip}"]
}