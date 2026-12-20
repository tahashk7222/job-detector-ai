"""Strict contract for the synthetic Gemini connectivity probe."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ConnectivityResponse(BaseModel):
    """A successful probe must recognize the image and follow the text request."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ready"]
    image_color: Literal["blue"]
