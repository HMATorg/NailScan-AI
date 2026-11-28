from __future__ import annotations

import csv
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.agents.core.registry import agent_registry
from app.agents.knowledge.repository import CURATED_CONDITIONS, CURATED_SOURCES
from app.agents.orchestrator.agent import bootstrap_agents
from app.agents.screening.rules import DEFAULT_SCREENING_RULES
from app.database.models import (
    AgentDefinition,
    ApplicationSetting,
    KnowledgeChunk,
    KnowledgeCondition,
    KnowledgeSource,
    ModelVersion,
    Permission,
    Role,
    RolePermission,
    ScreeningRule,
    User,
    UserRole,
)
from app.modules.inference.engine import sha256_file

logger = get_logger("seed")

DEFAULT_ROLES = {
    "guest": "Unauthenticated visitor with ephemeral screening access when enabled",
    "user": "Registered participant with personal screening history and reports",
    "reviewer": "Authorized clinical reviewer with access to explicitly shared/assigned screenings",
    "admin": "System administrator for health, model registry, users, and audit logs",
}

DEFAULT_PERMISSIONS = [
    ("screening:create", "Create and analyze nail screenings"),
    ("screening:read_own", "Read personal screening history and results"),
    ("screening:delete_own", "Delete personal screening data"),
    ("review:read_assigned", "Read explicitly shared or assigned screenings"),
    ("review:write_notes", "Record reviewer notes and agreement"),
    ("admin:users", "Manage users and roles"),
    ("admin:models", "Manage and activate registered model versions"),
    ("admin:audit", "Inspect operational and security audit logs"),
    ("admin:settings", "Configure system settings"),
]

ROLE_PERM_MAP = {
    "guest": ["screening:create"],
    "user": ["screening:create", "screening:read_own", "screening:delete_own"],
    "reviewer": [
        "screening:create",
        "screening:read_own",
        "screening:delete_own",
        "review:read_assigned",
        "review:write_notes",
    ],
    "admin": [p[0] for p in DEFAULT_PERMISSIONS],
}


async def seed_database(db: AsyncSession) -> None:
    settings = get_settings()

    # 1. Roles
    role_objs: dict[str, Role] = {}
    for name, desc in DEFAULT_ROLES.items():
        res = await db.execute(select(Role).where(Role.name == name))
        role = res.scalar_one_or_none()
        if role is None:
            role = Role(name=name, description=desc)
            db.add(role)
            await db.flush()
        role_objs[name] = role

    # 2. Permissions
    perm_objs: dict[str, Permission] = {}
    for code, desc in DEFAULT_PERMISSIONS:
        res = await db.execute(select(Permission).where(Permission.code == code))
        perm = res.scalar_one_or_none()
        if perm is None:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            await db.flush()
        perm_objs[code] = perm

    for rname, pcodes in ROLE_PERM_MAP.items():
        for pcode in pcodes:
            res = await db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role_objs[rname].id,
                    RolePermission.permission_id == perm_objs[pcode].id,
                )
            )
            if res.scalar_one_or_none() is None:
                db.add(RolePermission(role_id=role_objs[rname].id, permission_id=perm_objs[pcode].id))

    # 3. Bootstrap Admin & Reviewer accounts
    for email, password, display, role_name in [
        (settings.initial_admin_email, settings.initial_admin_password, "System Administrator", "admin"),
        (settings.initial_reviewer_email, settings.initial_reviewer_password, "Clinical Reviewer", "reviewer"),
    ]:
        res = await db.execute(select(User).where(User.email == email.lower()))
        user = res.scalar_one_or_none()
        if user is None:
            user = User(
                email=email.lower(),
                password_hash=hash_password(password),
                display_name=display,
                account_status="active",
            )
            db.add(user)
            await db.flush()
            db.add(UserRole(user_id=user.id, role_id=role_objs[role_name].id))

    # 4. Seed Model Versions from actual installed artifacts
    models_dir = settings.resolved_artifacts_dir / "models"
    eval_dir = settings.resolved_artifacts_dir / "evaluation"
    config_path = models_dir / "inference_config.json"
    bench_path = eval_dir / "validation_benchmark.csv"
    test_metrics_path = eval_dir / "test_metrics.json"

    if config_path.exists():
        inf_config = json.loads(config_path.read_text(encoding="utf-8"))
        champion_arch = inf_config.get("architecture", "densenet201")
        test_metrics = (
            json.loads(test_metrics_path.read_text(encoding="utf-8"))
            if test_metrics_path.exists()
            else {}
        )
        bench_rows: dict[str, dict] = {}
        if bench_path.exists():
            with bench_path.open("r", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    bench_rows[row["model"]] = {
                        "val_macro_f1": float(row["val_macro_f1"]),
                        "parameters": int(row["parameters"]),
                    }

        candidates = [
            ("densenet201", "champion_cnn.pth" if champion_arch == "densenet201" else "densenet201_best.pth"),
            ("efficientnetv2_s", "efficientnetv2_s_best.pth"),
            ("resnet50", "resnet50_best.pth"),
        ]
        for arch, fname in candidates:
            ckpt_file = models_dir / fname
            if not ckpt_file.exists():
                continue
            version_str = f"nailscan-{arch}-v4"
            res = await db.execute(select(ModelVersion).where(ModelVersion.version == version_str))
            if res.scalar_one_or_none() is not None:
                continue
            is_champ = arch == champion_arch
            metrics_payload = dict(bench_rows.get(arch, {}))
            if is_champ and test_metrics:
                metrics_payload["internal_test"] = test_metrics
            db.add(
                ModelVersion(
                    model_name=f"NailScan {arch}",
                    architecture=arch,
                    version=version_str,
                    artifact_checksum=sha256_file(ckpt_file),
                    artifact_location=f"artifacts/models/{fname}",
                    configuration=inf_config,
                    metrics=metrics_payload,
                    activation_status="active" if is_champ else "registered",
                    is_champion=is_champ,
                )
            )

    # 5. Default Application Settings
    defaults = [
        ("enable_guest_screening", {"enabled": settings.enable_guest_screening}, "Allow ephemeral guest screenings"),
        ("guest_retention_hours", {"hours": settings.guest_retention_hours}, "Retention window for ephemeral guest images"),
        ("registered_retention_days", {"days": 365}, "Default retention window for registered user screenings"),
    ]
    for key, val, desc in defaults:
        res = await db.execute(select(ApplicationSetting).where(ApplicationSetting.key == key))
        if res.scalar_one_or_none() is None:
            db.add(ApplicationSetting(key=key, value=val, description=desc))

    # 6. Seed Phase II Agent Definitions (A01-A07)
    bootstrap_agents()
    for meta in agent_registry.list_metadata():
        res = await db.execute(select(AgentDefinition).where(AgentDefinition.agent_key == meta.agent_key))
        if res.scalar_one_or_none() is None:
            db.add(
                AgentDefinition(
                    agent_key=meta.agent_key,
                    name=meta.agent_name,
                    version=meta.agent_version,
                    description=meta.description,
                    configuration={
                        "agent_id": meta.agent_id,
                        "dependencies": meta.dependencies,
                        "tools": meta.tools,
                        "capabilities": meta.capabilities,
                    },
                    active=meta.active,
                )
            )

    # 7. Seed Curated Medical Knowledge Sources, Conditions & Chunks
    source_id_map: dict[str, str] = {}
    for src in CURATED_SOURCES:
        res = await db.execute(select(KnowledgeSource).where(KnowledgeSource.source_url == src["source_url"]))
        existing = res.scalar_one_or_none()
        if existing is None:
            existing = KnowledgeSource(
                title=src["title"],
                organization=src["organization"],
                source_url=src["source_url"],
                publication_date=src.get("publication_date"),
                content_version=src.get("content_version", "1.0"),
                review_status=src.get("review_status", "APPROVED"),
            )
            db.add(existing)
            await db.flush()
        source_id_map[src["key"]] = existing.id

    for cls_key, cond_data in CURATED_CONDITIONS.items():
        res = await db.execute(
            select(KnowledgeCondition).where(KnowledgeCondition.model_class_mapping == cls_key)
        )
        cond = res.scalar_one_or_none()
        if cond is None:
            cond = KnowledgeCondition(
                canonical_name=cond_data["canonical_name"],
                model_class_mapping=cls_key,
                structured_content=cond_data,
                review_status="APPROVED",
                content_version="2.0",
            )
            db.add(cond)
            await db.flush()
            for idx, chunk_text in enumerate(cond_data.get("chunks", [])):
                skeys = cond_data.get("source_keys", [])
                skey = skeys[idx % len(skeys)] if skeys else None
                if skey and skey in source_id_map:
                    db.add(
                        KnowledgeChunk(
                            source_id=source_id_map[skey],
                            condition_id=cond.id,
                            permitted_content=chunk_text,
                            chunk_metadata={"class": cls_key, "chunk_index": idx},
                        )
                    )

    # 8. Seed Versioned Screening Rules (A05)
    for r in DEFAULT_SCREENING_RULES:
        res = await db.execute(select(ScreeningRule).where(ScreeningRule.rule_key == r["rule_key"]))
        if res.scalar_one_or_none() is None:
            db.add(
                ScreeningRule(
                    rule_key=r["rule_key"],
                    rule_version=r["rule_version"],
                    rule_definition=r["rule_definition"],
                    source_reference=r["source_reference"],
                    approval_status=r["approval_status"],
                    active=r["active"],
                )
            )

    await db.commit()
    logger.info("database_seeded")
