from pydantic import BaseModel


class ProfilePhotoResponse(BaseModel):
    photo_url: str


class ProfilePhotoConfigResponse(BaseModel):
    max_size_bytes: int
    accepted_mime_types: list[str]
