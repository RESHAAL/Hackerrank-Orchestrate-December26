import sqlite3
import json
from pathlib import Path
from functools import lru_cache

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dataset"


class MarketingTools:

    def __init__(self):
        self.connections = {}

    def db(self, name):
        if name not in self.connections:
            path = DATA / f"{name}.sqlite"
            self.connections[name] = sqlite3.connect(
                f"file:{path}?mode=ro", uri=True
            )
            self.connections[name].row_factory = sqlite3.Row
        return self.connections[name]

    def query(self, database, sql, params=()):
        return [
            dict(row) for row in
            self.db(database).execute(sql, params).fetchall()
        ]

    def get_brief(self, campaign_id):
        for path in (DATA / "campaign_briefs").glob("*.md"):
            content = path.read_text(encoding="utf-8")
            if campaign_id in content:
                return {
                    "campaign_id": campaign_id,
                    "brief_file": path.name,
                    "content": content
                }
        return None

    def get_request(self, case_id):
        import pandas as pd

        requests = pd.read_csv(DATA / "sample_marketing_requests.csv")
        result = requests[requests.case_id == case_id]

        if result.empty:
            requests = pd.read_csv(DATA / "marketing_requests.csv")
            result = requests[requests.case_id == case_id]

        if result.empty:
            return None

        return result.iloc[0].where(
            result.iloc[0].notna(), None
        ).to_dict()

    def get_scopes(self, case_id):
        return self.query(
            "case_scopes",
            "SELECT * FROM case_scopes WHERE case_id = ?",
            (case_id,)
        )

    def get_ads(self, campaign_id):
        return self.query(
            "ads",
            "SELECT * FROM ads WHERE campaign_id = ?",
            (campaign_id,)
        )

    def get_deliveries(self, scope_ids, as_of):
        if not scope_ids:
            return []

        placeholders = ",".join("?" for _ in scope_ids)

        deliveries = self.query(
            "delivery_report",
            f"""
            SELECT * FROM delivery_report
            WHERE scope_id IN ({placeholders})
            AND delivery_date <= ?
            """,
            (*scope_ids, as_of)
        )

        scope_map = {
            s["scope_id"]: s
            for s in self.get_scopes_for_ids(scope_ids)
        }

        for delivery in deliveries:
            scope = scope_map.get(delivery["scope_id"], {})
            delivery.update(scope)

        return deliveries

    def get_scopes_for_ids(self, scope_ids):
        if not scope_ids:
            return []

        placeholders = ",".join("?" for _ in scope_ids)

        return self.query(
            "case_scopes",
            f"SELECT * FROM case_scopes WHERE scope_id IN ({placeholders})",
            tuple(scope_ids)
        )

    def get_outcomes(self, delivery_ids, as_of):
        if not delivery_ids:
            return []

        placeholders = ",".join("?" for _ in delivery_ids)

        return self.query(
            "outcome_reports",
            f"""
            SELECT * FROM outcome_reports
            WHERE delivery_id IN ({placeholders})
            AND reported_on <= ?
            ORDER BY reported_on
            """,
            (*delivery_ids, as_of)
        )

    def get_secondary(self, delivery_ids, as_of):
        if not delivery_ids:
            return []

        placeholders = ",".join("?" for _ in delivery_ids)

        return self.query(
            "secondary_reports",
            f"""
            SELECT * FROM secondary_reports
            WHERE delivery_id IN ({placeholders})
            AND reported_on <= ?
            ORDER BY reported_on
            """,
            (*delivery_ids, as_of)
        )

    def get_ad_limits(self, scope_ids, as_of):
        if not scope_ids:
            return []

        placeholders = ",".join("?" for _ in scope_ids)

        return self.query(
            "ad_limits",
            f"""
            SELECT * FROM ad_limits
            WHERE scope_id IN ({placeholders})
            AND effective_on <= ?
            AND reported_on <= ?
            ORDER BY reported_on
            """,
            (*scope_ids, as_of, as_of)
        )

    def get_ab_tests(self, delivery_ids, as_of):
        if not delivery_ids:
            return []

        placeholders = ",".join("?" for _ in delivery_ids)

        return self.query(
            "ab_tests",
            f"""
            SELECT * FROM ab_tests
            WHERE delivery_id IN ({placeholders})
            AND reported_on <= ?
            """,
            (*delivery_ids, as_of)
        )

    def get_video_segments(self, delivery_ids, as_of):
        if not delivery_ids:
            return []

        placeholders = ",".join("?" for _ in delivery_ids)

        return self.query(
            "video_segment_metrics",
            f"""
            SELECT * FROM video_segment_metrics
            WHERE delivery_id IN ({placeholders})
            AND reported_on <= ?
            ORDER BY delivery_id, segment_start_ms
            """,
            (*delivery_ids, as_of)
        )

    def get_creative_details(self, ad):
        path = DATA / ad.get("media_path", "")

        result = {
            "ad_id": ad.get("ad_id"),
            "copy": ad.get("ad_copy"),
            "cta": ad.get("cta"),
            "media_path": ad.get("media_path"),
            "media_exists": path.is_file(),
            "media_type": path.suffix.lower(),
        }

        if not path.is_file():
            return result

        if path.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
            try:
                from PIL import Image
                with Image.open(path) as img:
                    result["image_metadata"] = {
                        "width": img.width,
                        "height": img.height,
                        "format": img.format
                    }
            except Exception as exc:
                result["inspection_error"] = str(exc)

        return result

    def retrieve_case(self, case_id):
        request = self.get_request(case_id)

        if not request:
            raise ValueError(f"Unknown case: {case_id}")

        campaign_id = request["campaign_id"]
        brief = self.get_brief(campaign_id)
        scopes = self.get_scopes(case_id)

        scope_ids = [s["scope_id"] for s in scopes]

        deliveries = self.get_deliveries(
            scope_ids, request["as_of"]
        )

        delivery_ids = list({
            d["delivery_id"] for d in deliveries
        })

        ads = self.get_ads(campaign_id)
        ad_map = {a["ad_id"]: a for a in ads}

        return {
            "request": request,
            "brief": brief,
            "scopes": scopes,
            "ads": ads,
            "deliveries": deliveries,
            "outcomes": self.get_outcomes(
                delivery_ids, request["as_of"]
            ),
            "secondary": self.get_secondary(
                delivery_ids, request["as_of"]
            ),
            "limits": self.get_ad_limits(
                scope_ids, request["as_of"]
            ),
            "ab_tests": self.get_ab_tests(
                delivery_ids, request["as_of"]
            ),
            "video_segments": self.get_video_segments(
                delivery_ids, request["as_of"]
            ),
            "creatives": [
                self.get_creative_details(ad) for ad in ads
            ],
            "ad_map": ad_map
        }

    def close(self):
        for connection in self.connections.values():
            connection.close()
        self.connections.clear()


if __name__ == "__main__":
    tools = MarketingTools()
    case = tools.retrieve_case("case_01")

    for key, value in case.items():
        if key != "ad_map":
            print(key, len(value) if isinstance(value, list) else "OK")

    tools.close()
