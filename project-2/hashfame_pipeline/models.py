"""Structured influencer record (normalized for Sheets + downstream)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass
class InfluencerRecord:
    name: str
    handle: str
    followers: str
    engagement_rate: str
    category: str
    image_url: str

    def to_sheet_row(self) -> list:
        return [
            self.name,
            self.handle,
            self.followers,
            self.engagement_rate,
            self.category,
            self.image_url,
        ]

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "handle": self.handle,
            "followers": self.followers,
            "engagementRate": self.engagement_rate,
            "category": self.category,
            "image": self.image_url,
            "name": self.name,
        }
