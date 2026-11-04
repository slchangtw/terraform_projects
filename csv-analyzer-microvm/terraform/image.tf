locals {
  image_name     = local.name
  base_image_arn = "arn:${data.aws_partition.current.partition}:lambda:${data.aws_region.current.region}:aws:microvm-image:al2023-1"
  microvm_memory = 4096
  max_csv_mb     = 50
}

# aws_lambdamicrovms_image has no hooks / memory arguments yet, so the image is
# managed through the Lambda MicroVMs API with a small script.
resource "terraform_data" "image" {
  triggers_replace = [
    local.image_name,
    aws_s3_object.microvm_code.key,
    aws_iam_role.build.arn,
    local.microvm_memory,
    local.max_csv_mb,
    local.model_id,
    filemd5("${path.module}/../scripts/manage_image.py"),
  ]

  input = {
    name   = local.image_name
    region = data.aws_region.current.region
  }

  provisioner "local-exec" {
    command = "uv run --with boto3 python ${path.module}/../scripts/manage_image.py apply"
    environment = {
      AWS_REGION     = data.aws_region.current.region
      IMAGE_NAME     = local.image_name
      BASE_IMAGE_ARN = local.base_image_arn
      BUILD_ROLE_ARN = aws_iam_role.build.arn
      CODE_URI       = "s3://${aws_s3_object.microvm_code.bucket}/${aws_s3_object.microvm_code.key}"
      LOG_GROUP      = aws_cloudwatch_log_group.microvm.name
      MEMORY_MIB     = local.microvm_memory
      ENV_VARS = jsonencode({
        MODEL_ID   = local.model_id
        MAX_CSV_MB = tostring(local.max_csv_mb)
      })
    }
  }

  provisioner "local-exec" {
    when    = destroy
    command = "uv run --with boto3 python ${path.module}/../scripts/manage_image.py destroy"
    environment = {
      AWS_REGION = self.input.region
      IMAGE_NAME = self.input.name
    }
  }

  depends_on = [
    aws_iam_role_policy.build,
    aws_cloudwatch_log_group.microvm,
  ]
}
