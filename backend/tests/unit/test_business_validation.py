"""Unit tests for BusinessDNA validation."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.business import BusinessDNA, BusinessCreate


class TestBusinessDNAValidation:

    def test_valid_dna_passes(self):
        dna = BusinessDNA(
            name="Cafe Aroma",
            industry="cafe",
            location="Pune",
            target_customer="students",
            products_services="coffee, pastries",
            primary_goal="grow online presence",
        )
        assert dna.name == "Cafe Aroma"

    def test_blank_name_raises(self):
        with pytest.raises(ValidationError, match="must not be blank"):
            BusinessDNA(
                name="   ",
                industry="cafe",
                location="Pune",
                target_customer="students",
                products_services="coffee",
                primary_goal="grow",
            )

    def test_blank_industry_raises(self):
        with pytest.raises(ValidationError):
            BusinessDNA(
                name="My Business",
                industry="",
                location="Pune",
                target_customer="students",
                products_services="coffee",
                primary_goal="grow",
            )

    def test_blank_location_raises(self):
        with pytest.raises(ValidationError):
            BusinessDNA(
                name="My Business",
                industry="cafe",
                location="",
                target_customer="students",
                products_services="coffee",
                primary_goal="grow",
            )

    def test_optional_fields_default_none(self):
        dna = BusinessDNA(
            name="My Business",
            industry="cafe",
            location="Pune",
            target_customer="students",
            products_services="coffee",
            primary_goal="grow",
        )
        assert dna.description is None
        assert dna.known_competitors is None
        assert dna.website_url is None

    def test_optional_blank_string_becomes_none(self):
        dna = BusinessDNA(
            name="My Business",
            industry="cafe",
            location="Pune",
            target_customer="students",
            products_services="coffee",
            primary_goal="grow",
            description="   ",
        )
        assert dna.description is None

    def test_name_is_stripped(self):
        dna = BusinessDNA(
            name="  Cafe Aroma  ",
            industry="cafe",
            location="Pune",
            target_customer="students",
            products_services="coffee",
            primary_goal="grow",
        )
        assert dna.name == "Cafe Aroma"

    def test_missing_required_field_raises(self):
        with pytest.raises(ValidationError):
            BusinessDNA(
                name="Cafe Aroma",
                industry="cafe",
                location="Pune",
                # Missing target_customer, products_services, primary_goal
            )
