# Migration history reference

The consolidated document migration lineage recorded in the user's PowerShell output is:

`e300db7556af -> 9f4a2d7c1e60 -> 6a2d9f4c81b7 -> b3e7a91c5d20 -> c4d8a1f730b2 -> d7a9c2e4f610 -> e8b4c2d691a0 (head)`

The user subsequently ran `python -m alembic upgrade head` successfully and confirmed `e8b4c2d691a0 (head)`. The `training_programs` table then showed both `school_partnership_academic_year_id` and `college_engagement_id`. This records the user's reported live migration result; this bundle does not rerun migrations.

Do not rerun migrations blindly. Keep the user's database backup outside this ZIP.
