"""Pydantic v2 request schemas (FastAPI).  Responses are plain JSON documented in docs/API.md.

NOTE: written against the pydantic v2 / FastAPI API but NOT executed in the authoring sandbox (neither package was
installable offline).  The framework-agnostic validation in api.services is the second line of defence.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class SniffRequest(BaseModel):
    sample: str = Field(..., examples=["Coffee"])
    sniffs: int = Field(5, ge=1, le=10, description="readings averaged per observation")
    seed: int = Field(7, ge=0, le=1_000_000)


class MoleculeRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=400, examples=["COc1cc(C=O)ccc1O"])
    top_k: int = Field(15, ge=1, le=138)
    similar_k: int = Field(5, ge=0, le=20)
    explain_label: str | None = None


class SimilarityRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=400)
    k: int = Field(8, ge=1, le=50)
    exclude_exact: bool = False


class MixtureComponent(BaseModel):
    name: str = Field("", max_length=40)
    smiles: str = Field(..., min_length=1, max_length=400)
    weight: float = Field(1.0, ge=0)


class MixtureRequest(BaseModel):
    components: list[MixtureComponent] = Field(..., min_length=1, max_length=12)
    sniffs: int = Field(1, ge=1, le=10)
    seed: int = Field(0, ge=0, le=1_000_000)
    n_readings: int = Field(30, ge=5, le=200)
    sweep: bool = True


class EnoseSimulateRequest(BaseModel):
    sample: str
    condition: str = "standard"
    sniffs: int = Field(1, ge=1, le=10)
    n_obs: int = Field(100, ge=10, le=500)
    seed: int = Field(11, ge=0, le=1_000_000)


class DryRunRequest(BaseModel):
    cycles: int = Field(20, ge=5, le=200)
    corrupt_every: int = Field(9, ge=0, le=100)
    fail_gas_every: int = Field(13, ge=0, le=100)
    seed: int = Field(1, ge=0, le=1_000_000)
