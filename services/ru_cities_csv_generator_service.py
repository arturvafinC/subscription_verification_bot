import csv
import json
import json5
import os
import re
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class RuCitiesCsvGeneratorService:
    cities_url: str = "https://raw.githubusercontent.com/arbaev/russia-cities/master/russia-cities.json"
    phones_url: str = "https://raw.githubusercontent.com/sinups/phone-code-base/master/Data/phones-data.json"

    def generate_csv(self, output_csv_path: str) -> dict:
        os.makedirs(os.path.dirname(output_csv_path) or ".", exist_ok=True)

        cities = self._load_json_from_url(self.cities_url)
        phones = self._load_json_from_url(self.phones_url)

        cities_by_region = self._index_cities(cities)
        region_norm_to_code = self._build_region_norm_to_code(cities)
        phone_by_city_region = self._index_phone_codes(phones, region_norm_to_code)

        written = 0
        missing = 0
        total = 0

        with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["name", "region_code", "phone_city_code", "phone_country_code"],
            )
            writer.writeheader()

            for region_code, city_names in sorted(cities_by_region.items()):
                for city_name in sorted(city_names):
                    total += 1
                    city_norm = self._norm_text(city_name)
                    code = phone_by_city_region.get((city_norm, region_code))
                    if not code:
                        missing += 1
                        continue
                    writer.writerow(
                        {
                            "name": city_name,
                            "region_code": region_code,
                            "phone_city_code": code,
                            "phone_country_code": "7",
                        }
                    )
                    written += 1

        return {
            "output_csv_path": output_csv_path,
            "total_cities": total,
            "written": written,
            "missing": missing,
        }

    def _load_json_from_url(self, url: str):
        req = urllib.request.Request(url, headers={"User-Agent": "subscription_verification_bot"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read().decode('utf-8')
        
        if 'phones-data.json' in url:
            # Используем json5 для файла с телефонами, так как он может содержать невалидный JSON
            return json5.loads(data)
        else:
            # Для остальных файлов используем стандартный json
            return json.loads(data)

    @classmethod
    def _index_cities(cls, cities_json: list[dict]) -> dict[str, set[str]]:
        by_region: dict[str, set[str]] = {}
        for item in cities_json:
            region = item.get("region") or {}
            region_code = cls._normalize_region_code(region.get("code"))
            name = (item.get("name") or "").strip()
            if not region_code or not name:
                continue
            by_region.setdefault(region_code, set()).add(name)
        return by_region

    @classmethod
    def _build_region_norm_to_code(cls, cities_json: list[dict]) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for item in cities_json:
            region = item.get("region") or {}
            code = cls._normalize_region_code(region.get("code"))
            if not code:
                continue

            variants = []
            fullname = (region.get("fullname") or "").strip()
            name = (region.get("name") or "").strip()
            r_type = (region.get("type") or "").strip()
            if fullname:
                variants.append(fullname)
            if name and r_type:
                variants.append(f"{r_type} {name}")
                variants.append(f"{name} {r_type}")
            if name:
                variants.append(name)

            for v in variants:
                k = cls._norm_text(v)
                if not k:
                    continue
                mapping.setdefault(k, code)
        return mapping

    @staticmethod
    def _normalize_region_code(raw: object | None) -> str:
        if raw is None:
            return ""
        return str(raw).strip()

    @classmethod
    def _index_phone_codes(cls, phones_json: list[dict], region_norm_to_code: dict[str, str]) -> dict[tuple[str, str], str]:
        best: dict[tuple[str, str], str] = {}

        for row in phones_json:
            country = (row.get("country") or row.get("Страна") or "").strip()
            if cls._norm_text(country) != cls._norm_text("Россия"):
                continue

            city = (row.get("city") or row.get("Город") or "").strip()
            if not city:
                continue

            region = (row.get("region") or row.get("Регион") or "").strip()
            region_norm = cls._norm_text(region)
            region_code = region_norm_to_code.get(region_norm)

            if not region_code:
                if "москва" in region_norm and "москов" in region_norm:
                    region_code = "77" if cls._norm_text(city) == cls._norm_text("Москва") else "50"
                elif "санкт" in region_norm and "ленинград" in region_norm:
                    region_code = "78" if cls._norm_text(city) == cls._norm_text("Санкт-Петербург") else "47"

            if not region_code:
                continue

            raw_code = (row.get("code") or row.get("Код") or "").strip()
            phone_city_code = cls._extract_ru_code_digits(raw_code)
            if not phone_city_code:
                continue

            if phone_city_code.startswith("9"):
                continue

            if len(phone_city_code) < 3 or len(phone_city_code) > 5:
                continue

            key = (cls._norm_text(city), region_code)
            existing = best.get(key)
            if not existing:
                best[key] = phone_city_code
                continue

            try:
                if int(phone_city_code) < int(existing):
                    best[key] = phone_city_code
            except ValueError:
                if phone_city_code < existing:
                    best[key] = phone_city_code

        return best

    @staticmethod
    def _extract_ru_code_digits(raw_code: str) -> str | None:
        if not raw_code:
            return None

        s = raw_code.replace("(", " ").replace(")", " ")
        s = s.replace("+", " ")
        digits = re.sub(r"[^0-9]", "", s)
        if not digits:
            return None

        if digits.startswith("7"):
            digits = digits[1:]

        digits = digits.lstrip("0")
        return digits or None

    @staticmethod
    def _norm_text(s: str) -> str:
        s = (s or "").strip().lower().replace("ё", "е")
        s = re.sub(r"\s+", " ", s)
        s = s.replace("—", " ").replace("-", " ")
        s = re.sub(r"[^a-zа-я0-9 ]", " ", s)
        s = re.sub(r"\s+", " ", s).strip()

        stop_words = [
            "российская федерация",
            "область",
            "край",
            "республика",
            "автономный",
            "округ",
            "город",
            "г",
            "им",
            "и",
        ]
        tokens = [t for t in s.split() if t and t not in stop_words]
        return " ".join(tokens)
