# CSV Analyzer on AWS Lambda MicroVMs

Gradio web app to chat with an uploaded CSV. Each chat session runs in its own Firecracker-isolated Lambda MicroVM. The CSV stays in memory as a pandas DataFrame, and Amazon Nova Pro (`eu.amazon.nova-pro-v1:0`) answers by running pandas code through a `run_pandas` tool.

## Architecture

```
Gradio UI --boto3--> Lambda MicroVMs API (RunMicrovm, CreateMicrovmAuthToken, TerminateMicrovm)
Gradio UI --HTTPS + auth token--> MicroVM (FastAPI: /upload, /chat) --> Bedrock Nova Pro
```

- OpenTofu manages: artifact S3 bucket + code zip, build and execution IAM roles, CloudWatch log group, MicroVM image.
- The image is managed by `scripts/manage_image.py` (called from a `terraform_data` resource) because `aws_lambdamicrovms_image` has no `hooks` or memory arguments yet.
- MicroVM sessions are started and terminated by the UI. Idle policy: suspend after 10 min idle, terminate after 30 min suspended, 8 h max.

## Limits

- CSV: `.csv`, 50 MB, 5,000,000 rows, 500 columns
- Question: 2,000 characters, 6 tool calls per turn, code run timeout 20 s

## Prerequisites

- OpenTofu >= 1.10, `uv`, AWS credentials with permissions for Lambda MicroVMs, IAM, S3, CloudWatch Logs, Bedrock
- The state bucket in `terraform/provider.tf` must exist

## Deployment

```bash
tofu -chdir=terraform init
tofu -chdir=terraform apply
```

## Launch the web application

```bash
uv run --group ui python ui/gradio_app.py
```

Local credentials need `lambda:RunMicrovm`, `lambda:CreateMicrovmAuthToken`, `lambda:TerminateMicrovm`, `lambda:GetMicrovmImage`, and `iam:PassRole` on the execution role.

## Remove the infrastructure

```bash
tofu -chdir=terraform destroy
```

Destroy terminates running MicroVMs of the image and deletes it.
