"""HTML and table extractors for Telangana RERA project pages."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin
from bs4 import BeautifulSoup

TELANGANA_SEARCH_URL = "https://rerait.telangana.gov.in/SearchList/Search"
TELANGANA_DISTRICTS = (
    "Adilabad",
    "Bhadradri Kothagudem",
    "Hanamkonda",
    "Hyderabad",
    "Jagithyal",
    "Jangaon",
    "Jayashankar",
    "Jogulamba Gadwal",
    "Kamareddy",
    "Karimnagar",
    "Khammam",
    "Kumuram Bheem (Asifabad)",
    "Mahabubabad",
    "Mahabubnagar",
    "Mancherial",
    "Medak",
    "Medchal-Malkajgiri",
    "Nagarkurnool",
    "Nalgonda",
    "Narayanpet",
    "Nirmal",
    "Nizamabad",
    "Peddapalli",
    "Rajanna Sircilla",
    "Ranga Reddy",
    "Sangareddy",
    "Siddipet",
    "Suryapet",
    "Vikarabad",
    "Wanaparthy",
    "Warangal Rural",
    "Warangal Urban",
    "Yadadri Bhuvanagiri",
)
TELANGANA_PROJECT_TYPES = (
    "Commercial",
    "Residential",
    "Plotted Development",
    "Mixed Development (Residential & Commercial)",
    "Residential - TGHB",
)
_HEADER_LABEL_VALUES = {
    "projectname",
    "nameofproject",
    "promotername",
    "nameofpromoter",
    "projectstatus",
    "registrationstatus",
    "statusofproject",
    "status",
    "district",
    "mandal",
    "taluka",
    "village",
    "villagecitytown",
    "proposeddateofcompletion",
    "completiondate",
    "projecttype",
    "registrationnumber",
    "registrationno",
    "reranumber",
    "reraid",
    "serialnumber",
    "sno",
    "srno",
}


def _is_header_label(value: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", value.casefold())
    return normalized in _HEADER_LABEL_VALUES


def normalize_telanganadistrict(value: Optional[str]) -> Optional[str]:
    if not value or not value.strip():
        return None
    return next(
        (
            district
            for district in TELANGANA_DISTRICTS
            if district.casefold() == value.strip().casefold()
        ),
        None,
    )


def extract_label_value_pairs(soup: BeautifulSoup) -> Dict[str, str]:
    """Extract label-value pairs from Telangana RERA detail/print-preview tables."""
    pairs: Dict[str, str] = {}
    for row in soup.select("tr"):
        elements = row.find_all(["th", "td"], recursive=False)
        if (
            len(elements) < 2
            or all(element.name == "th" for element in elements)
            or any(element.find("table") for element in elements)
        ):
            continue
        cells = [element.get_text(" ", strip=True) for element in elements]
        for i in range(0, len(cells) - 1, 2):
            key = cells[i].rstrip(":").strip()
            value = cells[i + 1].strip()
            if key and value and not _is_header_label(value):
                pairs[key] = value

    for label in soup.find_all("label"):
        key = re.sub(r"\s*\*+$", "", label.get_text(" ", strip=True))
        key = key.rstrip(":").strip()
        if not key:
            continue

        value_element = None
        target_id = label.get("for")
        if target_id:
            value_element = soup.find(id=target_id)
        if value_element is None:
            value_element = label.find_next_sibling(
                ["input", "select", "textarea", "span", "p", "div"]
            )
        if value_element is None and label.parent is not None:
            value_element = label.parent.find(["input", "select", "textarea"])
        if value_element is None:
            continue

        if value_element.name == "select":
            selected = value_element.find("option", selected=True)
            value = (
                selected.get_text(" ", strip=True)
                if selected is not None
                else value_element.get_text(" ", strip=True)
            )
        elif value_element.name in {"input", "textarea"}:
            value = str(value_element.get("value") or "").strip()
        else:
            value = value_element.get_text(" ", strip=True)
        if value and not _is_header_label(value) and not pairs.get(key):
            pairs[key] = value
    return pairs


def extract_building_names(soup: BeautifulSoup) -> List[str]:
    """Extract building/tower names from project detail page."""
    names: List[str] = []
    for heading in soup.find_all(["h3", "h4", "strong", "td"]):
        txt = heading.get_text(" ", strip=True)
        if re.search(r"\b(Tower|Block|Building|Wing)\b", txt, re.I) and len(txt) < 120:
            if txt not in names:
                names.append(txt)
    return names


def extract_table_rows(soup: BeautifulSoup, keyword: str) -> List[Dict[str, str]]:
    """Extract rows from a table whose headers or preceding heading match keyword."""
    results: List[Dict[str, str]] = []
    for table in soup.find_all("table"):
        table_text = table.get_text(" ", strip=True)
        if keyword.lower() not in table_text.lower():
            continue
        headers = [th.get_text(" ", strip=True) for th in table.find_all("th")]
        if not headers:
            continue
        for tr in table.find_all("tr"):
            tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if tds and len(tds) == len(headers):
                results.append(dict(zip(headers, tds)))
    return results


def _section_fields(soup: BeautifulSoup, section_id: str, prefix: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    section = soup.find("div", id=section_id)
    if section is None:
        return fields
    for row in section.select("div.row"):
        columns = [
            element
            for element in row.find_all("div")
            if {"col-md-3", "col-sm-3"}.issubset(element.get("class", []))
        ]
        label = ""
        for column in columns:
            label_element = column.find("label")
            if label_element is not None:
                label = label_element.get_text(" ", strip=True).rstrip(":").strip()
                continue
            if not label:
                continue
            value_element = column.find(["input", "select", "textarea"])
            if value_element is None:
                value = column.get_text(" ", strip=True)
            elif value_element.name == "select":
                selected = value_element.find("option", selected=True)
                value = (
                    selected.get_text(" ", strip=True)
                    if selected is not None
                    else value_element.get_text(" ", strip=True)
                )
            elif value_element.name == "textarea":
                value = value_element.get_text(" ", strip=True)
            else:
                value = str(value_element.get("value") or "").strip()
            if value and not _is_header_label(value):
                fields[f"{prefix} - {label}"] = value
            label = ""

    for panel in section.select(".x_panel"):
        for key, value in extract_label_value_pairs(panel).items():
            fields.setdefault(f"{prefix} - {key}", value)
    return fields


def _building_details(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    buildings: List[Dict[str, Any]] = []
    for panel in soup.select(".x_panel"):
        heading = panel.find(["h2", "h3", "h4"])
        if heading is None or "building details" not in heading.get_text(" ", strip=True).lower():
            continue
        table = panel.find("table", class_="table")
        if table is None:
            continue
        rows = table.find_all("tr")
        index = 0
        while index < len(rows):
            cells = rows[index].find_all("td")
            if len(cells) != 11:
                index += 1
                continue
            texts = [cell.get_text(" ", strip=True) for cell in cells]
            building: Dict[str, Any] = {
                "serial_number": texts[0],
                "building_name": texts[2],
                "completion_date_label": texts[3],
                "basements": texts[4],
                "plinths": texts[5],
                "podiums": texts[6],
                "floors": texts[7],
                "stilts": texts[8],
                "open_parkings": texts[9],
                "closed_parkings": texts[10],
                "apartment_types": [],
            }
            if index + 1 < len(rows):
                for nested in rows[index + 1].find_all("table"):
                    headers = [
                        cell.get_text(" ", strip=True).lower()
                        for cell in nested.find_all("th")
                    ]
                    if not headers:
                        continue
                    for row in nested.find_all("tr")[1:]:
                        values = [cell.get_text(" ", strip=True) for cell in row.find_all("td")]
                        if len(values) != len(headers):
                            continue
                        building["apartment_types"].append(dict(zip(headers, values)))
            buildings.append(building)
            index += 2
    return buildings


def _plot_details(soup: BeautifulSoup) -> List[List[str]]:
    required_classes = {
        "table",
        "table-bordered",
        "table-responsive",
        "table-striped",
    }
    for table in soup.find_all("table"):
        if not required_classes.issubset(set(table.get("class", []))):
            continue
        rows = table.find_all("tr")
        if not rows or not any(
            "plot" in cell.get_text(" ", strip=True).casefold()
            for cell in rows[0].find_all("th")
        ):
            continue
        return [
            [cell.get_text(" ", strip=True) for cell in row.find_all("td")]
            for row in rows[1:]
            if row.find_all("td")
        ]
    return []


def _past_experience(soup: BeautifulSoup) -> List[Dict[str, str]]:
    section = soup.find("div", id="DivExp")
    if section is None:
        return []
    table = section.find("table", class_="grid-table") or section.find("table")
    if table is None:
        return []
    rows = table.find_all("tr")
    headers = [cell.get_text(" ", strip=True) for cell in rows[0].find_all(["th", "td"])] if rows else []
    return [
        dict(zip(headers, [cell.get_text(" ", strip=True) for cell in row.find_all("td")]))
        for row in rows[1:]
        if headers and len(row.find_all("td")) == len(headers)
    ]


def _building_aggregates(
    buildings: List[Dict[str, Any]],
) -> tuple[
    List[Dict[str, List[str]]],
    List[Dict[str, Dict[str, List[int]]]],
    List[List[Any]],
]:
    bhk_areas: List[Dict[str, List[str]]] = []
    saleable_counts: List[Dict[str, Dict[str, List[int]]]] = []
    building_totals: List[List[Any]] = []
    for building in buildings:
        area_by_type: Dict[str, List[str]] = {}
        counts_by_type: Dict[str, Dict[str, List[int]]] = {}
        total_units = 0
        total_booked = 0
        for apartment in building["apartment_types"]:
            apartment_type = re.sub(
                r"\s+", "", apartment.get("apartment type", "").lower()
            )
            area = apartment.get("saleable area (in sqmts)", "")
            if not apartment_type:
                continue
            if area:
                area_by_type.setdefault(apartment_type, [])
                if area not in area_by_type[apartment_type]:
                    area_by_type[apartment_type].append(area)
            units = _number(apartment.get("number of apartment"))
            booked = _number(apartment.get("number of booked apartment"))
            if units is None or booked is None or not area:
                continue
            counts_by_type.setdefault(apartment_type, {})
            counts_by_type[apartment_type].setdefault(area, [0, 0])
            counts_by_type[apartment_type][area][0] += units
            counts_by_type[apartment_type][area][1] += booked
            total_units += units
            total_booked += booked
        bhk_areas.append(area_by_type)
        saleable_counts.append(counts_by_type)
        building_totals.append(
            [building["building_name"], total_units, total_booked]
        )
    return bhk_areas, saleable_counts, building_totals


def _number(value: str) -> Optional[int]:
    match = re.fullmatch(r"\s*\d+\s*", value or "")
    return int(match.group().strip()) if match else None


def parse_project_detail_html(html: str, source_url: str = "") -> Dict[str, Any]:
    """Parse a Telangana RERA PrintPreview / detail page into a structured dict."""
    soup = BeautifulSoup(html, "html.parser")
    kv = extract_label_value_pairs(soup)
    kv.update(_section_fields(soup, "DivPInfo", "Promoter"))
    kv.update(_section_fields(soup, "DivProject", "Project"))

    def value_for(*labels: str) -> str:
        normalized = {re.sub(r"[^a-z0-9]", "", key.lower()): value for key, value in kv.items()}
        for label in labels:
            found = normalized.get(re.sub(r"[^a-z0-9]", "", label.lower()))
            if found and not _is_header_label(found):
                return found
            for key, value in normalized.items():
                if (
                    key.endswith(re.sub(r"[^a-z0-9]", "", label.lower()))
                    and value
                    and not _is_header_label(value)
                ):
                    return value
        return ""

    rera_id = value_for(
        "TelanganaRERA Project / Agent Registration Number",
        "RERA Registration Number",
        "RERA Registration No",
        "RERA ID",
        "RERA Number",
        "Project Registration Number",
        "Project Registration No",
        "Registration Number",
        "Registration No",
    )
    if (
        rera_id.casefold() in {"n/a", "na", "not available", "not applicable", "-", "--"}
        or _is_header_label(rera_id)
    ):
        rera_id = ""
    if not rera_id:
        page_text = soup.get_text(" ", strip=True)
        hidden_values = " ".join(
            str(element.get("value") or "")
            for element in soup.select("input[value], [data-rera-id]")
        )
        candidates = list(
            dict.fromkeys(
                re.findall(
                    r"\bP\d{10,}\b",
                    f"{page_text} {hidden_values}",
                    re.IGNORECASE,
                )
            )
        )
        if len(candidates) == 1:
            rera_id = candidates[0].upper()
    project_name = value_for("Project Name", "Name of the Project")
    promoter_name = value_for(
        "Promoter - Organization Name",
        "Promoter - Name",
        "Promoter Name",
        "Name of Promoter",
    )
    promoter_renames = {
        "Promoter - Name": "Promoter - Organization Name",
        "Promoter - Do you have any Past Experience ?": "Promoter - Past Experience",
        "Promoter - Any criminal or police case/ cases pending ?": "Promoter - Criminal Case Pending",
        "Promoter - Does Applicant have GST Number ?": "Promoter - GST Declaration",
    }
    for old_key, new_key in promoter_renames.items():
        if old_key in kv:
            kv[new_key] = kv.pop(old_key)

    district = value_for("District")
    mandal = value_for("Mandal", "Taluka")
    village = value_for("Village/City/Town", "Village")
    address = value_for("Project Address", "Address")
    pincode = value_for("Pin Code", "Pincode", "Postal Code")
    status = value_for("Project Status", "Registration Status", "Status of Project")

    building_details = _building_details(soup)
    bhk_areas, saleable_counts, building_totals = _building_aggregates(
        building_details
    )
    bhk_area = extract_table_rows(soup, "Saleable")
    plot_details = _plot_details(soup)
    past_exp = _past_experience(soup) or extract_table_rows(soup, "Past Experience")
    certificate_link = next(
        (
            urljoin(source_url, link.get("href", ""))
            for link in soup.select("a[href]")
            if ".pdf" in link.get("href", "").lower()
        ),
        "",
    )
    if not certificate_link:
        frame = soup.select_one("#divDocumentShowPopUp iframe[src]")
        if frame:
            certificate_link = urljoin(source_url, frame.get("src", ""))
    promoter_details = {
        key: value
        for key, value in kv.items()
        if key.lower().startswith("promoter - ")
        or any(term in key.lower() for term in ("promoter", "email", "mobile"))
    }

    return {
        "rera_id": rera_id,
        "project_name": project_name,
        "project_type": value_for(
            "Project - Project Type", "Project Type", "Type of Project"
        ),
        "promoter_name": promoter_name,
        "registration_status": status,
        "district": district or value_for("District"),
        "mandal": mandal or value_for("Mandal", "Taluka"),
        "village": village or value_for("Village/City/Town", "Village"),
        "address": address,
        "pincode": pincode,
        "registration_date": value_for(
            "Project - Approved Date",
            "Approved Date",
            "Date of Registration",
            "Registration Date",
        ),
        "commencement_date": value_for("Start Date", "Commencement Date"),
        "proposed_completion_date": value_for(
            "Proposed Date of Completion",
            "Project Completion Date",
            "Completion Date",
        ),
        "certificate_registration_id": value_for("Certificate Registration ID", "Registration ID"),
        "certificate_commencement_date": value_for("Certificate Commencement Date"),
        "certificate_end_date": value_for("Certificate End Date", "Certificate Ending Date"),
        "certificate_date": value_for("Certificate Date"),
        "certificate_url": certificate_link,
        "source_url": source_url,
        "total_buildings": len(building_details) if building_details else None,
        "promoter_details": promoter_details,
        "building_details": building_details,
        "plot_details": plot_details,
        "bhk_saleable_area": bhk_areas or bhk_area,
        "past_experience": past_exp,
        "raw_data": {
            **kv,
            "saleable_wise_total_sold": saleable_counts,
            "building_wise_total_sold": building_totals,
            "building_wise_full_details": building_details,
        },
    }
