from uuid import UUID

from app.models import Job, Profile, Resume
from app.schemas.common import ErrorResponse, SuccessResponse


def test_document_models_match_persistence_collections() -> None:
    assert Profile.Settings.name == "profile"
    assert Resume.Settings.name == "resumes"
    assert Job.Settings.name == "jobs"
    assert Profile.model_fields["user_id"].alias == "userId"

    profile_fields = Profile.model_json_schema(by_alias=True)["properties"]
    resume_fields = Resume.model_json_schema(by_alias=True)["properties"]
    job_fields = Job.model_json_schema(by_alias=True)["properties"]
    assert {"userId", "email", "credit"} <= profile_fields.keys()
    assert {"email", "resume", "last_updated"} <= resume_fields.keys()
    assert {
        "job_offer_id",
        "email",
        "role_search_string",
        "search_location",
        "role_title",
        "company",
        "location",
        "presence",
        "published_date",
        "description",
        "score",
        "time_stamp",
    } <= job_fields.keys()


def test_job_offer_constraints_and_generated_uuid() -> None:
    schema = Job.model_json_schema(by_alias=True)
    properties = schema["properties"]
    assert properties["presence"]["enum"] == ["on-site", "hybrid", "remote", "unknown"]
    assert properties["score"]["minimum"] == 0.0
    assert properties["score"]["maximum"] == 1.0
    assert properties["employees"]["anyOf"][0]["minimum"] == 0

    generated_id = Job.model_fields["job_offer_id"].default_factory()
    assert str(UUID(generated_id)) == generated_id
    assert Job.model_fields["salary_range"].default is None
    assert Job.model_fields["adapted_resume"].default is None


def test_common_response_envelopes_keep_expected_shape() -> None:
    success = SuccessResponse(job_offers=[])
    error = ErrorResponse(detail="Not found")

    assert success.model_dump() == {"status": "SUCCESS", "job_offers": []}
    assert error.model_dump() == {"status": "FAILURE", "detail": "Not found"}
