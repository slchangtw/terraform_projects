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

## Verify the app with the sample data

`sample/expenses.csv` (2,000 rows, columns `date`, `purpose`, `amount`, dates in 2025) can be used to check the deployment end to end.

1. Start the UI and upload `sample/expenses.csv`.
2. The status line should show `Loaded 2,000 rows x 3 columns` with a MicroVM ID.
3. Ask questions whose answers you can check with pandas, for example:
   - What is the total amount per purpose?
   - Which purpose has the highest total amount?
   - What is the average monthly spending?
4. Expand the **Step** blocks in each answer to see the pandas code and its output.
5. Compare with the expected numbers:

```bash
uv run --with pandas python -c "
import pandas as pd
df = pd.read_csv('sample/expenses.csv')
print(df.groupby('purpose')['amount'].sum().sort_values(ascending=False))
"
```

The top three purposes should be `Travel` (45162.06), `Education` (24520.09) and `Utilities` (20559.66).

## Remove the infrastructure

```bash
tofu -chdir=terraform destroy
```

Destroy terminates running MicroVMs of the image and deletes it.
