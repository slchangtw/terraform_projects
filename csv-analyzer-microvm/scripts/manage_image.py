import json
import os
import sys
import time

import boto3
from botocore.exceptions import ClientError

region = os.environ["AWS_REGION"]
name = os.environ["IMAGE_NAME"]
client = boto3.client("lambda-microvms", region_name=region)

BUILD_TIMEOUT_SECONDS = 1800
POLL_SECONDS = 10


sts = boto3.client("sts", region_name=region)
expected_arn = (
    f"arn:{sts.meta.partition}:lambda:{region}:"
    f"{sts.get_caller_identity()['Account']}:microvm-image:{name}"
)


def image_arn() -> str | None:
    try:
        return client.get_microvm_image(imageIdentifier=expected_arn)["imageArn"]
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceNotFoundException":
            return None
        raise


def image_config() -> dict:
    return {
        "baseImageArn": os.environ["BASE_IMAGE_ARN"],
        "buildRoleArn": os.environ["BUILD_ROLE_ARN"],
        "codeArtifact": {"uri": os.environ["CODE_URI"]},
        "logging": {"cloudWatch": {"logGroup": os.environ["LOG_GROUP"]}},
        "cpuConfigurations": [{"architecture": "ARM_64"}],
        "resources": [{"minimumMemoryInMiB": int(os.environ["MEMORY_MIB"])}],
        "environmentVariables": json.loads(os.environ["ENV_VARS"]),
        "hooks": {
            "port": 9000,
            "microvmImageHooks": {
                "ready": "ENABLED",
                "readyTimeoutInSeconds": 120,
                "validate": "ENABLED",
                "validateTimeoutInSeconds": 60,
            },
            "microvmHooks": {
                "run": "ENABLED",
                "runTimeoutInSeconds": 5,
                "resume": "ENABLED",
                "resumeTimeoutInSeconds": 5,
                "suspend": "ENABLED",
                "suspendTimeoutInSeconds": 5,
                "terminate": "ENABLED",
                "terminateTimeoutInSeconds": 5,
            },
        },
    }


def wait_for_build(arn: str, version: str) -> None:
    deadline = time.time() + BUILD_TIMEOUT_SECONDS
    while time.time() < deadline:
        builds = client.list_microvm_image_builds(
            imageIdentifier=arn, imageVersion=version
        )["items"]
        states = {b["buildState"] for b in builds}
        print(f"build {version}: {sorted(states) or 'no builds yet'}", flush=True)
        if "FAILED" in states:
            reasons = [b.get("stateReason", "") for b in builds if b["buildState"] == "FAILED"]
            sys.exit(f"Image build failed: {reasons}")
        if builds and states == {"SUCCESSFUL"}:
            return
        time.sleep(POLL_SECONDS)
    sys.exit("Timed out waiting for image build.")


def apply() -> None:
    config = image_config()
    arn = image_arn()
    if arn is None:
        response = client.create_microvm_image(name=name, **config)
    else:
        response = client.update_microvm_image(imageIdentifier=arn, **config)
    wait_for_build(response["imageArn"], response["imageVersion"])
    print(f"image {response['imageArn']} version {response['imageVersion']} ready")


def destroy() -> None:
    arn = image_arn()
    if arn is None:
        return
    token = None
    while True:
        kwargs = {"imageIdentifier": arn}
        if token:
            kwargs["nextToken"] = token
        page = client.list_microvms(**kwargs)
        for vm in page.get("items", []):
            if vm["state"] not in ("TERMINATING", "TERMINATED"):
                print(f"terminating {vm['microvmId']}")
                client.terminate_microvm(microvmIdentifier=vm["microvmId"])
        token = page.get("nextToken")
        if not token:
            break
    client.delete_microvm_image(imageIdentifier=arn)
    for _ in range(60):
        if image_arn() is None:
            return
        time.sleep(5)


if __name__ == "__main__":
    {"apply": apply, "destroy": destroy}[sys.argv[1]]()
