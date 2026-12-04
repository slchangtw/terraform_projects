output "image_name" {
  value      = local.image_name
  depends_on = [terraform_data.image]
}

output "image_arn" {
  value      = "arn:${data.aws_partition.current.partition}:lambda:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:microvm-image:${local.image_name}"
  depends_on = [terraform_data.image]
}

output "execution_role_arn" {
  value = aws_iam_role.execution.arn
}

output "log_group" {
  value = aws_cloudwatch_log_group.microvm.name
}

output "region" {
  value = data.aws_region.current.region
}
