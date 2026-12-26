from telangana.scraper.extractor import (
    TELANGANA_DISTRICTS,
    TELANGANA_PROJECT_TYPES,
    extract_label_value_pairs,
    normalize_telanganadistrict,
    parse_project_detail_html,
)
from telangana.services.notebook_export import build_notebook_record
from bs4 import BeautifulSoup


def test_extract_label_value_pairs_reads_adjacent_labels() -> None:
    soup = BeautifulSoup(
        "<table><tr><td>Project Name</td><td>River View</td>"
        "<td>District</td><td>Hyderabad</td></tr></table>",
        "html.parser",
    )

    assert extract_label_value_pairs(soup) == {
        "Project Name": "River View",
        "District": "Hyderabad",
    }


def test_extract_label_value_pairs_ignores_headers_mistaken_for_values() -> None:
    soup = BeautifulSoup(
        "<table><thead><tr><th>Project Name</th><th>Promoter Name</th></tr></thead>"
        "<tbody><tr><td>Project Name</td><td>Promoter Name</td></tr>"
        "<tr><td>Project Name</td><td>River View</td></tr></tbody></table>",
        "html.parser",
    )

    assert extract_label_value_pairs(soup) == {"Project Name": "River View"}


def test_extract_label_value_pairs_reads_form_labels() -> None:
    soup = BeautifulSoup(
        '<div class="form-group"><label for="project">Project Name</label>'
        '<input id="project" value="River View"></div>'
        '<div class="form-group"><label>District:</label>'
        '<span>Hyderabad</span></div>',
        "html.parser",
    )

    assert extract_label_value_pairs(soup) == {
        "Project Name": "River View",
        "District": "Hyderabad",
    }


def test_project_parser_keeps_unknown_status_empty_and_resolves_certificate_url() -> None:
    html = """
    <table>
      <tr><td>Project Name</td><td>River View</td></tr>
      <tr><td>Promoter Name</td><td>Example Estates</td></tr>
      <tr><td>Registration Number</td><td>TS/123</td></tr>
      <tr><td>District</td><td>Hyderabad</td></tr>
      <tr><td>Project Type</td><td>Residential</td></tr>
    </table>
    <a href="../files/certificate.pdf">Certificate</a>
    """

    project = parse_project_detail_html(
        html,
        "https://rera.telangana.gov.in/projects/detail",
    )

    assert project["rera_id"] == "TS/123"
    assert project["project_name"] == "River View"
    assert project["promoter_name"] == "Example Estates"
    assert project["registration_status"] == ""
    assert project["certificate_url"] == "https://rera.telangana.gov.in/files/certificate.pdf"


def test_project_parser_finds_registration_id_when_detail_label_is_missing() -> None:
    project = parse_project_detail_html(
        '<div>Project Name: River View</div>'
        '<input type="hidden" name="RegistrationCode" value="P02500000001">'
    )

    assert project["rera_id"] == "P02500000001"


def test_project_parser_does_not_guess_between_multiple_registration_ids() -> None:
    project = parse_project_detail_html(
        "<div>Project Name: River View</div>"
        "<span>P02500000001</span><span>P02500000002</span>"
    )

    assert project["rera_id"] == ""


def test_project_parser_preserves_notebook_sections_and_building_rows() -> None:
    html = """
    <div id="DivPInfo"><div class="x_panel"><table>
      <tr><td>Name</td><td>Example Estates</td></tr>
      <tr><td>Email</td><td>info@example.test</td></tr>
    </table></div></div>
    <div id="DivProject"><div class="x_panel"><table>
      <tr><td>Project Name</td><td>River View</td></tr>
      <tr><td>District</td><td>Hyderabad</td></tr>
      <tr><td>Project Type</td><td>Residential</td></tr>
    </table></div></div>
    <div class="x_panel"><h2>Building Details</h2><table class="table">
      <tr><td>1</td><td>Code</td><td>Tower A</td><td>31/12/2030</td><td>1</td>
        <td>1</td><td>0</td><td>10</td><td>0</td><td>12</td><td>2</td></tr>
      <tr><td><table><tr><th>Apartment Type</th><th>Saleable area (in sqmts)</th>
        <th>Number of Apartment</th><th>Number of Booked Apartment</th></tr>
        <tr><td>2 BHK</td><td>110</td><td>40</td><td>12</td></tr></table></td></tr>
    </table></div>
    <div id="DivExp"><table class="grid-table"><tr><th>Project</th><th>Year</th></tr>
      <tr><td>Prior work</td><td>2020</td></tr></table></div>
    <div class="x_panel"><h2>Plot Details</h2>
      <table class="table table-bordered table-responsive table-striped">
      <tr><th>Plot Number</th><th>Area</th></tr><tr><td>7</td><td>180</td></tr>
      </table>
    </div>
    """

    project = parse_project_detail_html(html)

    assert project["project_name"] == "River View"
    assert project["district"] == "Hyderabad"
    assert project["project_type"] == "Residential"
    assert project["promoter_details"]["Promoter - Organization Name"] == "Example Estates"
    assert project["building_details"][0]["building_name"] == "Tower A"
    assert project["building_details"][0]["completion_date_label"] == "31/12/2030"
    assert project["building_details"][0]["apartment_types"][0]["apartment type"] == "2 BHK"
    assert project["bhk_saleable_area"] == [{"2bhk": ["110"]}]
    assert project["raw_data"]["building_wise_total_sold"] == [["Tower A", 40, 12]]
    assert project["raw_data"]["saleable_wise_total_sold"] == [
        {"2bhk": {"110": [40, 12]}}
    ]
    assert project["plot_details"] == [["7", "180"]]
    assert project["past_experience"] == [{"Project": "Prior work", "Year": "2020"}]
    record = build_notebook_record(project)
    assert record["Building Names"] == ["Tower A - 31/12/2030"]
    assert record["Building wise completion date"] == ["Tower A - 31/12/2030"]
    assert record["Total Parking Area (In sqmts)"] == ["2"]


def test_project_details_fill_matching_workbook_columns() -> None:
    html = """
    <div id="DivProject"><div class="x_panel"><table>
      <tr><td>Project Name</td><td>River View</td></tr>
      <tr><td>Authority Name</td><td>GHMC</td></tr>
      <tr><td>Plan Approval Number</td><td>GHMC/123</td></tr>
      <tr><td>Project Status</td><td>New Project</td></tr>
      <tr><td>Project Type</td><td>Residential</td></tr>
      <tr><td>District</td><td>Hyderabad</td></tr>
      <tr><td>Mandal</td><td>Shaikpet</td></tr>
      <tr><td>Village/City/Town</td><td>Jubilee Hills</td></tr>
    </table></div></div>
    """
    project = parse_project_detail_html(html)
    project["rera_id"] = "P02500000001"
    project["raw_data"]["listing"] = {
        "serial_number": "17",
        "last_modified_date": "31/08/2018 00:00:00",
    }

    record = build_notebook_record(project)

    assert len(record) == 62
    assert record["Project Name"] == "River View"
    assert record["Serial_Number"] == "17"
    assert record["Project - Authority Name"] == "GHMC"
    assert record["Project - Plan Approval Number"] == "GHMC/123"
    assert record["Project - Project Status"] == "New Project"
    assert record["Project - Project Type"] == "Residential"
    assert record["Project - District"] == "Hyderabad"
    assert record["Project - Mandal"] == "Shaikpet"
    assert record["Project - Village/City/Town"] == "Jubilee Hills"
    assert record["Building Names"] == []
    assert record["RERA_ID"] == "P02500000001"


def test_project_parser_reads_notebook_project_and_promoter_form_rows() -> None:
    html = """
    <div id="DivPInfo">
      <div class="row">
        <div class="col-md-3 col-sm-3"><label>Name</label></div>
        <div class="col-md-3 col-sm-3"><input value="Example Estates"></div>
      </div>
    </div>
    <div id="DivProject">
      <div class="row">
        <div class="col-md-3 col-sm-3"><label>Authority Name</label></div>
        <div class="col-md-3 col-sm-3"><input value="GHMC"></div>
      </div>
      <div class="row">
        <div class="col-md-3 col-sm-3"><label>Project Status</label></div>
        <div class="col-md-3 col-sm-3"><select><option selected>New Project</option></select></div>
      </div>
      <div class="row">
        <div class="col-md-3 col-sm-3"><label>Project Name</label></div>
        <div class="col-md-3 col-sm-3"><input value="River View"></div>
      </div>
      <div class="row">
        <div class="col-md-3 col-sm-3"><label>Pin Code</label></div>
        <div class="col-md-3 col-sm-3"><input value="500033"></div>
      </div>
    </div>
    """

    project = parse_project_detail_html(html)
    record = build_notebook_record(project)

    assert project["promoter_name"] == "Example Estates"
    assert project["project_name"] == "River View"
    assert project["registration_status"] == "New Project"
    assert project["pincode"] == "500033"
    assert project["promoter_details"]["Promoter - Organization Name"] == "Example Estates"
    assert record["Project - Authority Name"] == "GHMC"
    assert record["Project - Project Status"] == "New Project"


def test_district_normalization_uses_official_portal_labels() -> None:
    assert normalize_telanganadistrict(" hyderabad ") == "Hyderabad"
    assert normalize_telanganadistrict("Hydrabad") is None
    assert "Hyderabad" in TELANGANA_DISTRICTS


def test_project_type_options_match_registered_project_search() -> None:
    assert TELANGANA_PROJECT_TYPES == (
        "Commercial",
        "Residential",
        "Plotted Development",
        "Mixed Development (Residential & Commercial)",
        "Residential - TGHB",
    )
