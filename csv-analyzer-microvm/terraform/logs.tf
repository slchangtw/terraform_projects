resource "aws_cloudwatch_log_group" "microvm" {
  name              = "/aws/lambda-microvms/${local.name}"
  retention_in_days = 7
}
