"""Object storage adapter (Aliyun OSS / MinIO) for COA and MSDS compliance documents."""

from __future__ import annotations

from pathlib import PurePosixPath


class ObjectStorageClient:
    """Unified object storage interface for raw material compliance documents."""

    def __init__(
        self,
        *,
        provider: str = "minio",
        endpoint: str = "http://127.0.0.1:9000",
        bucket: str = "xingchen-bio-docs",
        access_key: str = "",
        secret_key: str = "",
    ) -> None:
        self.provider = provider
        self.endpoint = endpoint.rstrip("/")
        self.bucket = bucket
        self.access_key = access_key
        self.secret_key = secret_key

    def build_object_key(self, *, company_id: int, category: str, filename: str) -> str:
        safe_name = PurePosixPath(filename).name
        return f"tenant-{company_id}/{category}/{safe_name}"

    def upload_bytes(
        self,
        *,
        company_id: int,
        category: str,
        filename: str,
        content: bytes,
        content_type: str = "application/pdf",
    ) -> str:
        """Upload binary content and return its accessible object URL."""
        key = self.build_object_key(company_id=company_id, category=category, filename=filename)
        # TODO: Wire boto3 / oss2 SDK client when credentials are provisioned
        _ = (content, content_type)
        return f"{self.endpoint}/{self.bucket}/{key}"
