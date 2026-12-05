#!/usr/bin/env python3
"""Build organization.json from the department, employee, and project CSVs.

The output follows orgjson/schema.json. Project members are employee ids so
each member resolves to an employee in the same department.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import jsonschema
from jsonschema import Draft7Validator, FormatChecker

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SCHEMA_PATH = ROOT / "schema.json"
OUTPUT_PATH = ROOT / "organization.json"


def read_csv(name: str) -> list[dict[str, str]]:
    path = DATA_DIR / name
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build_organization(
    departments: list[dict[str, str]],
    employees: list[dict[str, str]],
    projects: list[dict[str, str]],
) -> tuple[dict, list[str]]:
    employees_by_dept: dict[str, list[dict[str, str]]] = {}
    for employee in employees:
        employees_by_dept.setdefault(employee["department_id"], []).append(employee)

    projects_by_dept: dict[str, list[dict[str, str]]] = {}
    for project in projects:
        projects_by_dept.setdefault(project["department_id"], []).append(project)

    all_skills: list[str] = []
    department_records = []
    for department in departments:
        dept_id = department["id"]
        employee_records = []
        for employee in employees_by_dept.get(dept_id, []):
            skills = [skill for skill in employee["skills"].split(";") if skill]
            all_skills.extend(skills)
            employee_records.append(
                {
                    "id": employee["id"],
                    "name": employee["name"],
                    "position": employee["position"],
                    "skills": skills,
                    "years_of_service": int(employee["years_of_service"]),
                }
            )

        project_records = []
        for project in projects_by_dept.get(dept_id, []):
            member_ids = [
                member_id
                for member_id in project["member_ids"].split(";")
                if member_id
            ]
            project_records.append(
                {
                    "name": project["name"],
                    "status": project["status"],
                    "members": member_ids,
                    "deadline": project["deadline"],
                }
            )

        department_records.append(
            {
                "id": dept_id,
                "name": department["name"],
                "budget": float(department["budget"]),
                "employees": employee_records,
                "projects": project_records,
            }
        )

    return {
        "name": "Siu Industries",
        "founded": "2005-06-15",
        "departments": department_records,
    }, all_skills


def calculate_statistics(organization: dict, all_skills: list[str]) -> dict:
    departments = organization["departments"]
    average_budget = sum(dept["budget"] for dept in departments) / len(departments)
    total_employees = sum(len(dept["employees"]) for dept in departments)

    years = [
        employee["years_of_service"]
        for department in departments
        for employee in department["employees"]
    ]
    average_years = sum(years) / len(years) if years else 0

    status_counts = Counter(
        project["status"]
        for department in departments
        for project in department["projects"]
    )

    return {
        "averageDepartmentBudget": round(average_budget, 2),
        "totalEmployees": total_employees,
        "skillDistribution": dict(Counter(all_skills)),
        "departmentSizes": {
            department["name"]: len(department["employees"])
            for department in departments
        },
        "projectStatusDistribution": dict(status_counts),
        "averageYearsOfService": round(average_years, 2),
    }


def build_document() -> dict:
    departments = read_csv("departments.csv")
    employees = read_csv("employees.csv")
    projects = read_csv("projects.csv")
    organization, all_skills = build_organization(departments, employees, projects)
    return {
        "metadata": {
            "version": "1.0",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "generator": "OrganizationDataGenerator",
        },
        "organization": organization,
        "statistics": calculate_statistics(organization, all_skills),
    }


def validate(document: dict) -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft7Validator(schema, format_checker=FormatChecker()).validate(document)


def main() -> None:
    document = build_document()
    validate(document)
    with OUTPUT_PATH.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2)
        handle.write("\n")
    stats = document["statistics"]
    print(
        f"Wrote {OUTPUT_PATH} "
        f"({len(document['organization']['departments'])} departments, "
        f"{stats['totalEmployees']} employees)"
    )


if __name__ == "__main__":
    main()
