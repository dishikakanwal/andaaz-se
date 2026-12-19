"""Save recordings and recipes to Amazon S3, and list saved recipes.

S3 is optional: if S3_BUCKET is not set in .env, the app still works locally.
"""
import json
import os

import boto3
from dotenv import load_dotenv

load_dotenv()
BUCKET = os.getenv("S3_BUCKET")


def enabled() -> bool:
    return bool(BUCKET)


def _s3():
    # boto3 reads AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY and AWS_REGION from the environment
    return boto3.client("s3", region_name=os.getenv("AWS_REGION", "ap-south-1"))


def save(key: str, audio_bytes: bytes, audio_ext: str, transcript: dict, recipe: dict) -> str:
    """Store the original audio, its transcript and the recipe under one id."""
    s3 = _s3()
    s3.put_object(Bucket=BUCKET, Key=f"recordings/{key}{audio_ext}", Body=audio_bytes)
    s3.put_object(
        Bucket=BUCKET,
        Key=f"transcripts/{key}.json",
        Body=json.dumps(transcript, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json",
    )
    s3.put_object(
        Bucket=BUCKET,
        Key=f"recipes/{key}.json",
        Body=json.dumps(recipe, ensure_ascii=False, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    return f"s3://{BUCKET}/recipes/{key}.json"


def list_recipes() -> list[dict]:
    """Return [{'key': ..., 'title': ...}] for every saved recipe, newest first."""
    s3 = _s3()
    resp = s3.list_objects_v2(Bucket=BUCKET, Prefix="recipes/")
    items = sorted(resp.get("Contents", []), key=lambda o: o["LastModified"], reverse=True)
    out = []
    for obj in items:
        body = s3.get_object(Bucket=BUCKET, Key=obj["Key"])["Body"].read()
        recipe = json.loads(body)
        out.append({"key": obj["Key"], "title": recipe.get("title", obj["Key"]), "recipe": recipe})
    return out
