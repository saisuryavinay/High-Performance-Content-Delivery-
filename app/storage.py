from abc import ABC, abstractmethod
from pathlib import Path

import boto3
from botocore.client import BaseClient


class StorageService(ABC):
    @abstractmethod
    def put_bytes(self, key: str, content: bytes, content_type: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_bytes(self, key: str) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def head(self, key: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    def copy(self, source_key: str, dest_key: str, content_type: str | None = None) -> None:
        raise NotImplementedError


class LocalStorageService(StorageService):
    def __init__(self, root: str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def put_bytes(self, key: str, content: bytes, content_type: str) -> None:
        self._path(key).write_bytes(content)

    def get_bytes(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def head(self, key: str) -> dict:
        path = self._path(key)
        stat = path.stat()
        return {'ContentLength': stat.st_size}

    def copy(self, source_key: str, dest_key: str, content_type: str | None = None) -> None:
        source = self._path(source_key)
        self._path(dest_key).write_bytes(source.read_bytes())


class S3StorageService(StorageService):
    def __init__(
        self,
        endpoint_url: str,
        region: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool,
    ):
        protocol_endpoint = endpoint_url
        if secure and endpoint_url.startswith('http://'):
            protocol_endpoint = endpoint_url.replace('http://', 'https://', 1)
        self.bucket = bucket
        self.client: BaseClient = boto3.client(
            's3',
            endpoint_url=protocol_endpoint,
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self) -> None:
        buckets = self.client.list_buckets().get('Buckets', [])
        if not any(bucket['Name'] == self.bucket for bucket in buckets):
            self.client.create_bucket(Bucket=self.bucket)

    def put_bytes(self, key: str, content: bytes, content_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content, ContentType=content_type)

    def get_bytes(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        return response['Body'].read()

    def head(self, key: str) -> dict:
        return self.client.head_object(Bucket=self.bucket, Key=key)

    def copy(self, source_key: str, dest_key: str, content_type: str | None = None) -> None:
        self.client.copy_object(
            Bucket=self.bucket,
            CopySource={'Bucket': self.bucket, 'Key': source_key},
            Key=dest_key,
            ContentType=content_type,
            MetadataDirective='REPLACE' if content_type else 'COPY',
        )
