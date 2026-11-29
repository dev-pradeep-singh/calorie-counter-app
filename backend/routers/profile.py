import logging

from fastapi import APIRouter, Depends, HTTPException, status
from postgrest.exceptions import APIError

from backend.db import Repo, get_repo
from backend.schemas import Profile, ProfileIn

log = logging.getLogger(__name__)
router = APIRouter(prefix="/profile", tags=["profile"])

# Left unchanged unless the request sends them: setup sends no macro goals, and older
# clients send no diet.
OPTIONAL_FIELDS = {"goal_protein", "goal_carbs", "goal_fat", "goal_fiber", "diet"}
# Columns added by later migrations (supabase/migrations/). Until a migration has run,
# PostgREST rejects them with PGRST204; save the rest rather than fail the whole profile.
NEWER_COLUMNS = {"diet"}


@router.get("", response_model=Profile)
def get_profile(repo: Repo = Depends(get_repo)):
    profile = repo.get_profile()
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    return profile


@router.put("", response_model=Profile)
def put_profile(body: ProfileIn, repo: Repo = Depends(get_repo)):
    fields = body.model_dump()
    for key in OPTIONAL_FIELDS - body.model_fields_set:
        fields.pop(key)
    try:
        return repo.upsert_profile(fields)  # the id comes from the token, never the body
    except APIError as e:
        newer = NEWER_COLUMNS & fields.keys()
        if e.code != "PGRST204" or not newer:
            raise
        log.warning("Profile saved without %s: run the newer migrations in Supabase", sorted(newer))
        return repo.upsert_profile({k: v for k, v in fields.items() if k not in newer})
