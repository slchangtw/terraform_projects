resource "aws_s3_bucket" "artifacts" {
  bucket_prefix = "csv-analyzer-microvm-"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

data "archive_file" "microvm_code" {
  type        = "zip"
  source_dir  = "${path.module}/../microvm"
  output_path = "${path.module}/.build/microvm.zip"
  excludes    = ["__pycache__", "libs/__pycache__"]
}

resource "aws_s3_object" "microvm_code" {
  bucket = aws_s3_bucket.artifacts.id
  key    = "microvm/${data.archive_file.microvm_code.output_md5}.zip"
  source = data.archive_file.microvm_code.output_path
  etag   = data.archive_file.microvm_code.output_md5
}
