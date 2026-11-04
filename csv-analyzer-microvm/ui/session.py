import time

import boto3
import requests

from get_tofu_outputs import get_tofu_outputs

TOKEN_TTL_MINUTES = 30
TOKEN_REFRESH_SECONDS = 25 * 60
READY_TIMEOUT_SECONDS = 90
IDLE_POLICY = {
    "maxIdleDurationSeconds": 600,
    "suspendedDurationSeconds": 1800,
    "autoResumeEnabled": True,
}


class MicrovmSession:
    def __init__(self):
        outputs = get_tofu_outputs()
        self.client = boto3.client("lambda-microvms", region_name=outputs["region"])
        self.image_name = outputs["image_name"]
        self.execution_role_arn = outputs["execution_role_arn"]
        self.log_group = outputs["log_group"]
        self.microvm_id: str | None = None
        self.endpoint: str | None = None
        self._token: str | None = None
        self._token_at = 0.0

    def start(self) -> None:
        image = self.client.get_microvm_image(imageIdentifier=self.image_name)
        response = self.client.run_microvm(
            imageIdentifier=image["imageArn"],
            imageVersion=image["latestActiveImageVersion"],
            executionRoleArn=self.execution_role_arn,
            idlePolicy=IDLE_POLICY,
            maximumDurationInSeconds=28800,
            logging={"cloudWatch": {"logGroup": self.log_group}},
        )
        self.microvm_id = response["microvmId"]
        self.endpoint = response["endpoint"]
        self._wait_ready()

    def _refresh_token(self) -> str:
        if self._token is None or time.time() - self._token_at > TOKEN_REFRESH_SECONDS:
            response = self.client.create_microvm_auth_token(
                microvmIdentifier=self.microvm_id,
                expirationInMinutes=TOKEN_TTL_MINUTES,
                allowedPorts=[{"port": 8080}],
            )
            self._token = response["authToken"]["X-aws-proxy-auth"]
            self._token_at = time.time()
        return self._token

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        headers = {
            "X-aws-proxy-auth": self._refresh_token(),
            "X-aws-proxy-port": "8080",
        }
        return requests.request(
            method,
            f"https://{self.endpoint}{path}",
            headers=headers,
            timeout=kwargs.pop("timeout", 120),
            **kwargs,
        )

    def _wait_ready(self) -> None:
        deadline = time.time() + READY_TIMEOUT_SECONDS
        while time.time() < deadline:
            try:
                if self.request("GET", "/health", timeout=5).ok:
                    return
            except requests.RequestException:
                pass
            time.sleep(2)
        raise TimeoutError("MicroVM did not become ready in time.")

    def terminate(self) -> None:
        if self.microvm_id:
            try:
                self.client.terminate_microvm(microvmIdentifier=self.microvm_id)
            finally:
                self.microvm_id = None
                self.endpoint = None
                self._token = None
