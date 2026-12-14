"""Defines the models used in the main database.
All models should have explicit id column for the ingester to work properly."""

from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import F, Q
from django.db.models.expressions import RawSQL
from django.db.models.functions import MD5, Concat


class Md5Text(models.Func):
    """md5 of the column's text cast. jsonb uniqueness follows the stored text."""

    function = "MD5"
    template = "md5((%(expressions)s)::text)"

    def __init__(self, expression, **extra):
        extra.setdefault("output_field", models.TextField())
        super().__init__(expression, **extra)


class StatusChoices(models.TextChoices):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"
    ERROR = "ERROR"
    MISS = "MISS"
    DONE = "DONE"


class SimplifiedStatusChoices(models.TextChoices):
    PASS = "P"
    FAIL = "F"
    INCONCLUSIVE = "I"


class Labs(models.Model):
    """Dimension table for labs (test `runtime` / build `lab`)."""

    id = models.AutoField(primary_key=True)
    name = models.TextField(unique=True)

    class Meta:
        db_table = "labs"

    def __str__(self) -> str:
        return self.name


class LabDaily(models.Model):
    id = models.AutoField(primary_key=True)
    day = models.DateField()
    origin = models.CharField(max_length=100)
    lab = models.ForeignKey(
        Labs,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
    )

    build_pass = models.IntegerField(default=0)
    build_failed = models.IntegerField(default=0)
    build_inc = models.IntegerField(default=0)

    boot_pass = models.IntegerField(default=0)
    boot_failed = models.IntegerField(default=0)
    boot_inc = models.IntegerField(default=0)

    test_pass = models.IntegerField(default=0)
    test_failed = models.IntegerField(default=0)
    test_inc = models.IntegerField(default=0)

    class Meta:
        db_table = "lab_daily"
        constraints = [
            models.UniqueConstraint(
                fields=["day", "origin", "lab"],
                name="lab_daily_grain",
            )
        ]
        indexes = [
            models.Index(fields=["origin", "day"], name="lab_daily_origin_day"),
        ]


class Issues(models.Model):
    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    id = models.TextField(primary_key=True)
    version = models.IntegerField()  # version is also part of the primary key in kcidb
    origin = models.TextField()
    report_url = models.TextField(blank=True, null=True)
    report_subject = models.TextField(blank=True, null=True)
    culprit_code = models.BooleanField(blank=True, null=True)
    culprit_tool = models.BooleanField(blank=True, null=True)
    culprit_harness = models.BooleanField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    misc = models.JSONField(blank=True, null=True)
    categories = ArrayField(models.TextField(), blank=True, null=True)

    class Meta:
        db_table = "issues"
        unique_together = (("id", "version"),)
        indexes = [
            models.Index(fields=["field_timestamp"], name="issues__timestamp"),
            GinIndex(fields=["categories"], name="issues_categories"),
            models.Index(fields=["culprit_code"], name="issues_culprit_code"),
            models.Index(fields=["culprit_harness"], name="issues_culprit_harness"),
            models.Index(fields=["culprit_tool"], name="issues_culprit_tool"),
            models.Index(fields=["origin"], name="issues_origin"),
        ]


class Checkouts(models.Model):
    # time this entry was ingested
    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    id = models.TextField(primary_key=True)
    origin = models.TextField()
    tree_name = models.TextField(blank=True, null=True)
    git_repository_url = models.TextField(blank=True, null=True)
    git_commit_hash = models.TextField(blank=True, null=True)
    git_commit_name = models.TextField(blank=True, null=True)
    git_repository_branch = models.TextField(blank=True, null=True)
    patchset_files = models.JSONField(blank=True, null=True)
    patchset_hash = models.TextField(blank=True, null=True)
    message_id = models.TextField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    # time reported by the submission
    start_time = models.DateTimeField(blank=True, null=True)
    log_url = models.TextField(blank=True, null=True)
    log_excerpt = models.CharField(max_length=16384, blank=True, null=True)
    valid = models.BooleanField(blank=True, null=True)
    misc = models.JSONField(blank=True, null=True)
    git_commit_message = models.TextField(blank=True, null=True)
    git_repository_branch_tip = models.BooleanField(blank=True, null=True)
    git_commit_tags = ArrayField(models.TextField(), blank=True, null=True)
    origin_builds_finish_time = models.DateTimeField(blank=True, null=True)
    origin_tests_finish_time = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "checkouts"
        indexes = [
            models.Index(fields=["field_timestamp"], name="checkouts__timestamp"),
            models.Index(fields=["git_commit_hash"], name="checkouts_commit_hash"),
            models.Index(fields=["git_commit_name"], name="checkouts_commit_name"),
            GinIndex(fields=["git_commit_tags"], name="checkouts_commit_tags"),
            models.Index(fields=["git_repository_branch"], name="checkouts_git_branch"),
            models.Index(fields=["git_repository_url"], name="checkouts_git_url"),
            models.Index(fields=["origin"], name="checkouts_origin"),
            models.Index(fields=["start_time"], name="checkouts_start_time"),
            models.Index(fields=["tree_name"], name="checkouts_tree_name"),
        ]


class CommitIdentity(models.Model):
    id = models.AutoField(primary_key=True)
    email = models.TextField(default="", blank=True)
    name = models.TextField(default="", blank=True)

    class Meta:
        db_table = "commit_identity"
        constraints = [
            models.UniqueConstraint(
                fields=["email", "name"],
                name="commit_identity_email_name",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>"


class Commits(models.Model):
    id = models.AutoField(primary_key=True)
    git_commit_hash = models.TextField(unique=True)
    author_identity = models.ForeignKey(
        CommitIdentity,
        on_delete=models.PROTECT,
        related_name="authored_commits",
        blank=True,
        null=True,
    )
    author_date = models.DateTimeField(blank=True, null=True)
    committer_identity = models.ForeignKey(
        CommitIdentity,
        on_delete=models.PROTECT,
        related_name="committed_commits",
        blank=True,
        null=True,
    )
    committer_date = models.DateTimeField(blank=True, null=True)
    fetched_from_url = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "commits"

    def __str__(self) -> str:
        return self.git_commit_hash


class CommitMessage(models.Model):
    commit = models.ForeignKey(
        Commits,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="message_row",
        db_column="commit_id",
    )
    subject = models.TextField(blank=True, null=True)
    message = models.BinaryField(blank=True, null=True)

    class Meta:
        db_table = "commit_message"


class CommitParents(models.Model):
    id = models.AutoField(primary_key=True)
    commit = models.ForeignKey(
        Commits,
        on_delete=models.CASCADE,
        related_name="parent_edges",
        db_index=False,
    )
    parent = models.ForeignKey(
        Commits,
        on_delete=models.CASCADE,
        related_name="child_edges",
        db_index=False,
    )
    ord = models.SmallIntegerField()

    class Meta:
        db_table = "commit_parents"
        constraints = [
            models.UniqueConstraint(
                fields=["commit", "ord"],
                name="commit_parents_commit_ord",
            ),
        ]
        indexes = [
            models.Index(fields=["parent"], name="commit_parents_parent_id"),
        ]


class TextLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.TextField(unique=True)

    class Meta:
        abstract = True


class CheckoutTree(models.Model):
    """Origin, tree name, repository URL, and branch. Null means that key was omitted."""

    id = models.AutoField(primary_key=True)
    origin = models.TextField(blank=True, null=True)
    tree_name = models.TextField(blank=True, null=True)
    git_repository_url = models.TextField(blank=True, null=True)
    git_repository_branch = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "checkout_trees"
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "origin",
                    "tree_name",
                    "git_repository_url",
                    "git_repository_branch",
                ],
                name="checkout_trees_identity",
                nulls_distinct=False,
            ),
        ]


class LogUrlLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.TextField()

    class Meta:
        db_table = "lookup_log_url"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_log_url_md5"),
        ]


class LogExcerptLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.TextField()

    class Meta:
        db_table = "lookup_log_excerpt"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_log_excerpt_md5"),
        ]


class PatchsetFilesLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.JSONField()

    class Meta:
        db_table = "lookup_patchset_files"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_patchset_files_md5"),
        ]


class MiscLookup(models.Model):
    id = models.BigAutoField(primary_key=True)
    value = models.JSONField()

    class Meta:
        db_table = "lookup_misc"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_misc_md5"),
        ]


class FactCheckouts(models.Model):
    # Column order is 8-byte, 4-byte, bool, then text, so the tuple has no padding.
    start_time = models.DateTimeField(blank=True, null=True)
    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    origin_builds_finish_time = models.DateTimeField(blank=True, null=True)
    origin_tests_finish_time = models.DateTimeField(blank=True, null=True)
    misc = models.ForeignKey(
        MiscLookup,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        db_index=False,
        related_name="+",
    )
    id = models.AutoField(primary_key=True)
    commit = models.ForeignKey(
        Commits,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="+",
    )
    # db_index=False: fact_checkouts_tree_start starts with tree_id.
    tree = models.ForeignKey(
        CheckoutTree,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        db_index=False,
        related_name="+",
    )
    log_url = models.ForeignKey(
        LogUrlLookup,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        db_index=False,
        related_name="+",
    )
    log_excerpt = models.ForeignKey(
        LogExcerptLookup,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        db_index=False,
        related_name="+",
    )
    patchset_files = models.ForeignKey(
        PatchsetFilesLookup,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        db_index=False,
        related_name="+",
    )
    valid = models.BooleanField(blank=True, null=True)
    git_repository_branch_tip = models.BooleanField(blank=True, null=True)
    # UniqueConstraint, not unique=True: unique=True also builds a text_pattern_ops index.
    kci_id = models.TextField()
    git_commit_name = models.TextField(blank=True, null=True)
    patchset_hash = models.TextField(blank=True, null=True)
    message_id = models.TextField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    git_commit_tags = ArrayField(models.TextField(), blank=True, null=True)

    class Meta:
        db_table = "fact_checkouts"
        constraints = [
            models.UniqueConstraint(fields=["kci_id"], name="fact_checkouts_kci_id"),
        ]
        indexes = [
            models.Index(fields=["start_time"], name="fact_checkouts_start_time"),
            models.Index(
                fields=["tree", "start_time"],
                name="fact_checkouts_tree_start",
            ),
            models.Index(fields=["field_timestamp"], name="fact_checkouts__timestamp"),
            GinIndex(fields=["git_commit_tags"], name="fact_checkouts_commit_tags"),
        ]


class StatusIdField(models.CharField):
    """PostgreSQL's single-byte "char" type."""

    def db_type(self, connection):
        return '"char"'


class StatusLookup(models.Model):
    id = StatusIdField(max_length=1, primary_key=True)
    value = models.TextField(unique=True)

    class Meta:
        db_table = "lookup_status"


class OriginLookup(TextLookup):
    class Meta:
        db_table = "lookup_origin"


class ArchitectureLookup(TextLookup):
    class Meta:
        db_table = "lookup_architecture"


class ConfigNameLookup(TextLookup):
    class Meta:
        db_table = "lookup_config_name"


class CompilerLookup(TextLookup):
    class Meta:
        db_table = "lookup_compiler"


class CommentLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.TextField()

    class Meta:
        db_table = "lookup_comment"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_comment_md5"),
        ]


class CommandLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.TextField()

    class Meta:
        db_table = "lookup_command"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_command_md5"),
        ]


class ConfigUrlLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.TextField()

    class Meta:
        db_table = "lookup_config_url"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_config_url_md5"),
        ]


class OutputFilesLookup(models.Model):
    id = models.AutoField(primary_key=True)
    value = models.JSONField()

    class Meta:
        db_table = "lookup_output_files"
        constraints = [
            models.UniqueConstraint(Md5Text("value"), name="lookup_output_files_md5"),
        ]


def lookup_fk(model, *, db_index=False):
    return models.ForeignKey(
        model,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        db_index=db_index,
        related_name="+",
    )


class FactBuilds(models.Model):
    # Group columns by alignment. A stub build can have only its KCIDB id.
    start_time = models.DateTimeField(blank=True, null=True)
    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    duration = models.FloatField(blank=True, null=True)
    misc = lookup_fk(MiscLookup)
    id = models.AutoField(primary_key=True)
    config_name = lookup_fk(ConfigNameLookup, db_index=True)
    architecture = lookup_fk(ArchitectureLookup)
    compiler = lookup_fk(CompilerLookup)
    origin = lookup_fk(OriginLookup)
    lab = lookup_fk(Labs)
    checkout = lookup_fk(FactCheckouts, db_index=True)
    log_url = lookup_fk(LogUrlLookup)
    log_excerpt = lookup_fk(LogExcerptLookup)
    output_files = lookup_fk(OutputFilesLookup)
    input_files = lookup_fk(OutputFilesLookup)
    config_url = lookup_fk(ConfigUrlLookup)
    command = lookup_fk(CommandLookup)
    comment = lookup_fk(CommentLookup)
    status = lookup_fk(StatusLookup)
    is_dummy = models.BooleanField(blank=True, null=True)
    kci_id = models.TextField()

    class Meta:
        db_table = "fact_builds"
        # Avoid the extra text_pattern_ops index Django adds for unique=True.
        constraints = [
            models.UniqueConstraint(fields=["kci_id"], name="fact_builds_kci_id"),
        ]
        indexes = [
            models.Index(fields=["start_time"], name="fact_builds_start_time"),
            models.Index(
                fields=["origin", "start_time"], name="fact_builds_origin_start"
            ),
            models.Index(fields=["field_timestamp"], name="fact_builds__timestamp"),
        ]


class Builds(models.Model):
    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    checkout = models.ForeignKey(
        Checkouts, db_constraint=False, on_delete=models.DO_NOTHING
    )
    id = models.TextField(primary_key=True)
    origin = models.TextField()
    comment = models.TextField(blank=True, null=True)
    start_time = models.DateTimeField(blank=True, null=True)
    duration = models.FloatField(blank=True, null=True)
    architecture = models.TextField(blank=True, null=True)
    command = models.TextField(blank=True, null=True)
    compiler = models.TextField(blank=True, null=True)
    # input/output files are an array of objects containing file fields such as name and url
    input_files = models.JSONField(blank=True, null=True)
    output_files = models.JSONField(blank=True, null=True)
    config_name = models.TextField(blank=True, null=True)
    config_url = models.TextField(blank=True, null=True)
    log_url = models.TextField(blank=True, null=True)
    log_excerpt = models.CharField(max_length=16384, blank=True, null=True)
    misc = models.JSONField(blank=True, null=True)
    lab = models.ForeignKey(
        Labs,
        null=True,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        db_index=False,
    )
    status = models.CharField(
        max_length=10, choices=StatusChoices.choices, blank=True, null=True
    )
    series = models.GeneratedField(
        expression=MD5(
            Concat(
                F("config_name"),
                F("compiler"),
                F("architecture"),
            ),
        ),
        output_field=models.TextField(blank=True, null=True),
        db_persist=True,
    )

    class Meta:
        db_table = "builds"
        indexes = [
            models.Index(fields=["field_timestamp"], name="builds__timestamp"),
            models.Index(fields=["architecture"], name="builds_architecture"),
            models.Index(fields=["compiler"], name="builds_compiler"),
            models.Index(fields=["config_name"], name="builds_config_name"),
            models.Index(fields=["origin"], name="builds_origin"),
            models.Index(fields=["start_time"], name="builds_start_time"),
            models.Index(fields=["series"], name="builds_series_idx"),
            models.Index(fields=["status"], name="builds_status"),
            models.Index(fields=["lab"], name="builds_lab_id"),
        ]


class Tests(models.Model):
    # Disables automatic pytest test discovery for this class
    __test__ = False

    class UnitPrefix(models.TextChoices):
        METRIC = "metric"
        BINARY = "binary"

    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    build = models.ForeignKey(Builds, db_constraint=False, on_delete=models.DO_NOTHING)
    id = models.TextField(primary_key=True)
    origin = models.TextField()
    environment_comment = models.TextField(blank=True, null=True)
    environment_misc = models.JSONField(blank=True, null=True)
    path = models.TextField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    log_url = models.TextField(blank=True, null=True)
    log_excerpt = models.CharField(max_length=16384, blank=True, null=True)
    status = models.CharField(
        max_length=10, choices=StatusChoices.choices, blank=True, null=True
    )
    start_time = models.DateTimeField(blank=True, null=True)
    duration = models.FloatField(blank=True, null=True)
    # input/output files are an array of objects containing file fields such as name and url
    input_files = models.JSONField(blank=True, null=True)
    output_files = models.JSONField(blank=True, null=True)
    misc = models.JSONField(blank=True, null=True)
    lab = models.ForeignKey(
        Labs,
        null=True,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        db_index=False,
    )
    number_value = models.FloatField(blank=True, null=True)
    environment_compatible = ArrayField(models.TextField(), blank=True, null=True)
    number_prefix = models.CharField(
        max_length=10, choices=UnitPrefix.choices, blank=True, null=True
    )
    number_unit = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "tests"
        indexes = [
            models.Index(fields=["field_timestamp"], name="tests__timestamp"),
            GinIndex(
                fields=["environment_compatible"], name="tests_environment_compatible"
            ),
            models.Index(fields=["origin"], name="tests_origin"),
            models.Index(fields=["path"], name="tests_path"),
            models.Index(
                RawSQL("(environment_misc ->> 'platform')", []),
                name="tests_platform_idx",
            ),
            models.Index(fields=["start_time"], name="tests_start_time"),
            models.Index(fields=["status"], name="tests_status"),
            # IMPORTANT: the next index is defined with where `environment_misc -> 'platform' IS NOT NULL`
            # This is not the desired behavior, it should be where
            # `environment_misc ->> 'platform' IS NOT NULL`, attention to the `->>`.
            # However Django doesn't seem to allow this format in a `condition` (Q) parameter. And we
            # must use `condition` since we are using the `fields` param as well. See PostgreSQL note on:
            # https://docs.djangoproject.com/en/5.2/topics/db/queries/#module-django.db.models.fields.json
            #
            # The fix is that in the migration we create the right condition separately, using raw sql.
            # *Check the migration for when this was added*.
            models.Index(
                fields=["origin", "start_time"],
                condition=Q(environment_misc__platform__isnull=False),
                name="tests_origin_time_platform",
            ),
            models.Index(fields=["lab"], name="tests_lab_id"),
        ]


class Incidents(models.Model):
    field_timestamp = models.DateTimeField(
        db_column="_timestamp", blank=True, null=True
    )
    id = models.TextField(primary_key=True)
    origin = models.TextField()
    issue = models.ForeignKey(Issues, db_constraint=False, on_delete=models.DO_NOTHING)
    issue_version = models.IntegerField()
    build = models.ForeignKey(
        Builds, db_constraint=False, null=True, blank=True, on_delete=models.DO_NOTHING
    )
    test = models.ForeignKey(
        Tests, db_constraint=False, null=True, blank=True, on_delete=models.DO_NOTHING
    )
    present = models.BooleanField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    misc = models.JSONField(blank=True, null=True)

    class Meta:
        db_table = "incidents"
        indexes = [
            models.Index(fields=["field_timestamp"], name="incidents__timestamp"),
            # Since there is no such thing as a composite foreign key, there is no automatic index on
            # (issue_id, issue_version). But since the issue_id alone is defined as an FK, there is
            # an automatic index on it. So we just need to add an index on issue_version alone.
            models.Index(fields=["issue_version"], name="incidents_issue_version"),
            models.Index(fields=["origin"], name="incidents_origin"),
        ]


class HardwareStatus(models.Model):
    pk = models.CompositePrimaryKey(
        "test_origin",
        "platform",
        "checkout_id",
    )
    checkout_id = models.TextField()
    test_origin = models.CharField(max_length=100)
    platform = models.CharField(max_length=100)

    compatibles = ArrayField(models.TextField(), null=True)
    start_time = models.DateTimeField()

    # build status
    build_pass = models.IntegerField(default=0)
    build_failed = models.IntegerField(default=0)
    build_inc = models.IntegerField(default=0)

    # boot status
    boot_pass = models.IntegerField(default=0)
    boot_failed = models.IntegerField(default=0)
    boot_inc = models.IntegerField(default=0)

    # test status
    test_pass = models.IntegerField(default=0)
    test_failed = models.IntegerField(default=0)
    test_inc = models.IntegerField(default=0)

    class Meta:
        db_table = "hardware_status"
        indexes = [
            models.Index(
                fields=["test_origin", "start_time"], name="hw_status_origin_time"
            ),
            models.Index(fields=["checkout_id"], name="hw_status_checkout_id"),
        ]


class HardwareDailyBuilds(models.Model):
    pk = models.CompositePrimaryKey(
        "checkout_day",
        "test_origin",
        "build_origin",
        "build_lab",
        "platform",
        "checkout_id",
    )
    checkout_day = models.DateField()
    checkout_id = models.TextField()
    checkout_origin = models.CharField(max_length=100, blank=True, null=True)
    test_origin = models.CharField(max_length=100)
    build_origin = models.CharField(max_length=100)
    build_lab = models.TextField()
    platform = models.CharField(max_length=100)

    compatibles = ArrayField(models.TextField(), null=True)

    build_pass = models.IntegerField(default=0)
    build_failed = models.IntegerField(default=0)
    build_inc = models.IntegerField(default=0)

    class Meta:
        db_table = "hardware_daily_builds"
        indexes = [
            models.Index(
                fields=["build_origin", "checkout_day"], name="hw_daily_builds_org_day"
            ),
            models.Index(
                fields=["checkout_origin", "checkout_day"],
                name="hw_daily_builds_co_day",
            ),
        ]


class HardwareDailyTests(models.Model):
    pk = models.CompositePrimaryKey(
        "checkout_day",
        "test_origin",
        "test_lab",
        "platform",
        "checkout_id",
    )
    checkout_day = models.DateField()
    checkout_id = models.TextField()
    checkout_origin = models.CharField(max_length=100, blank=True, null=True)
    test_origin = models.CharField(max_length=100)
    test_lab = models.TextField()
    platform = models.CharField(max_length=100)

    compatibles = ArrayField(models.TextField(), null=True)

    boot_pass = models.IntegerField(default=0)
    boot_failed = models.IntegerField(default=0)
    boot_inc = models.IntegerField(default=0)

    test_pass = models.IntegerField(default=0)
    test_failed = models.IntegerField(default=0)
    test_inc = models.IntegerField(default=0)

    class Meta:
        db_table = "hardware_daily_tests"
        indexes = [
            models.Index(
                fields=["test_origin", "checkout_day"], name="hw_daily_tests_org_day"
            ),
            models.Index(
                fields=["checkout_origin", "checkout_day"],
                name="hw_daily_tests_co_day",
            ),
        ]


class LatestCheckout(models.Model):
    id = models.AutoField(primary_key=True)
    checkout_id = models.TextField()
    start_time = models.DateTimeField()

    origin = models.CharField(max_length=100)
    tree_name = models.TextField(null=True, blank=True)
    git_repository_url = models.TextField(null=True, blank=True)
    git_repository_branch = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "latest_checkout"
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "origin",
                    "tree_name",
                    "git_repository_url",
                    "git_repository_branch",
                ],
                name="latest_checkout_unique",
                nulls_distinct=False,
            ),
        ]
        indexes = [
            models.Index(fields=["checkout_id"], name="latest_checkout_checkout_id"),
        ]


class PendingTest(models.Model):
    test_id = models.TextField(primary_key=True)
    origin = models.CharField(max_length=100)
    platform = models.CharField(max_length=100, null=True)
    compatible = ArrayField(models.TextField(), null=True)
    build_id = models.TextField()
    # Keep `status` during the migration phase; removing it would break the
    # ingester and process_pending flows that still read/write this field.
    status = models.CharField(
        max_length=1, choices=SimplifiedStatusChoices.choices, null=True
    )
    is_boot = models.BooleanField()

    path = models.TextField(blank=True, null=True)
    start_time = models.DateTimeField(blank=True, null=True)
    lab = models.TextField(blank=True, null=True)
    full_status = models.CharField(
        max_length=10, choices=StatusChoices.choices, blank=True, null=True
    )

    class Meta:
        db_table = "pending_test"


class ProcessedListingItems(models.Model):
    listing_item_key = models.BinaryField(
        max_length=32,
        primary_key=True,
    )  # this holds a sha256, thus digest_size = 32 bytes
    checkout_id = models.TextField()
    # If we already processed an item, but the previous status is null and the new one is not-null,
    # we need to process it again. That's why we store the status here.
    status = models.CharField(
        max_length=1, choices=SimplifiedStatusChoices.choices, null=True
    )

    class Meta:
        db_table = "processed_listing_items"
        indexes = [
            models.Index(fields=["checkout_id"], name="phs_checkout_id"),
        ]


class PendingBuilds(models.Model):
    build_id = models.TextField(primary_key=True)
    origin = models.CharField(max_length=100)
    checkout_id = models.TextField()
    status = models.CharField(
        max_length=1, choices=SimplifiedStatusChoices.choices, null=True
    )

    class Meta:
        db_table = "pending_builds"


class TreeListing(models.Model):
    # Not using composite primary key here because
    # the combination for a unique tree can have null values
    # (origin, tree_name, branch, url)
    id = models.AutoField(primary_key=True)
    checkout_id = models.TextField()
    origin = models.TextField()
    tree_name = models.TextField(blank=True, null=True)
    git_repository_url = models.TextField(blank=True, null=True)
    git_repository_branch = models.TextField(blank=True, null=True)
    git_commit_hash = models.TextField(blank=True, null=True)
    git_commit_name = models.TextField(blank=True, null=True)
    git_commit_tags = ArrayField(models.TextField(), blank=True, null=True)
    start_time = models.DateTimeField(blank=True, null=True)

    build_pass = models.IntegerField(default=0)
    build_failed = models.IntegerField(default=0)
    build_inc = models.IntegerField(default=0)

    boot_pass = models.IntegerField(default=0)
    boot_failed = models.IntegerField(default=0)
    boot_inc = models.IntegerField(default=0)

    test_pass = models.IntegerField(default=0)
    test_failed = models.IntegerField(default=0)
    test_inc = models.IntegerField(default=0)

    class Meta:
        db_table = "tree_listing"
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "origin",
                    "tree_name",
                    "git_repository_url",
                    "git_repository_branch",
                    "git_commit_hash",
                ],
                name="tree_listing_tree_unique",
                nulls_distinct=False,
            ),
        ]
        indexes = [
            models.Index(fields=["start_time"], name="tree_listing_start_time"),
            models.Index(fields=["checkout_id"], name="tree_listing_checkout_id"),
        ]


class TreeTestsRollup(models.Model):
    """Rollup of per-status test counts for a single checkout (tree + commit).

    One row per unique combination of checkout identity (origin, tree, branch,
    repository URL, commit hash), test path group, build dimensions (config,
    architecture, compiler), hardware key, test execution context (platform,
    lab, origin), optional issue metadata, and whether the row covers boot
    tests. The counter fields feed tree-scoped tests views and APIs so clients
    can read pre-aggregated totals instead of scanning raw test rows.
    """

    origin = models.TextField()
    tree_name = models.TextField(blank=True, null=True)
    git_repository_branch = models.TextField(blank=True, null=True)
    git_repository_url = models.TextField(blank=True, null=True)
    git_commit_hash = models.TextField(blank=True, null=True)

    path_group = models.TextField()
    build_config_name = models.TextField()
    build_architecture = models.TextField()
    build_compiler = models.TextField()
    hardware_key = models.TextField()
    test_platform = models.TextField(blank=True, null=True)
    test_lab = models.TextField(blank=True, null=True)
    test_origin = models.TextField(blank=True, null=True)

    issue_id = models.TextField(blank=True, null=True)
    issue_version = models.IntegerField(blank=True, null=True)
    issue_uncategorized = models.BooleanField(default=False)

    is_boot = models.BooleanField(default=False)

    pass_tests = models.IntegerField(default=0)
    fail_tests = models.IntegerField(default=0)
    skip_tests = models.IntegerField(default=0)
    error_tests = models.IntegerField(default=0)
    miss_tests = models.IntegerField(default=0)
    done_tests = models.IntegerField(default=0)
    null_tests = models.IntegerField(default=0)
    total_tests = models.IntegerField(default=0)

    class Meta:
        db_table = "tree_tests_rollup"
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "origin",
                    "tree_name",
                    "git_repository_branch",
                    "git_repository_url",
                    "git_commit_hash",
                    "path_group",
                    "build_config_name",
                    "build_architecture",
                    "build_compiler",
                    "hardware_key",
                    "test_platform",
                    "test_lab",
                    "test_origin",
                    "issue_id",
                    "issue_version",
                    "issue_uncategorized",
                ],
                name="tree_tests_rollup_unique",
                nulls_distinct=False,
            ),
        ]
        indexes = [
            models.Index(
                fields=[
                    "origin",
                    "tree_name",
                    "git_repository_branch",
                    "git_repository_url",
                    "git_commit_hash",
                ],
                name="tree_tests_rollup_scope",
            ),
            models.Index(
                fields=["path_group", "total_tests"],
                name="tree_tests_rollup_group_total",
            ),
        ]


class HardwareRegistrySiliconVendor(models.Model):
    id = models.TextField(primary_key=True)
    type = models.CharField(max_length=64, blank=True)
    url = models.TextField(blank=True, null=True)
    details = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "hardware_registry_silicon_vendors"

    def __str__(self) -> str:
        return self.id


class HardwareRegistryPlatformVendor(models.Model):
    id = models.TextField(primary_key=True)
    type = models.CharField(max_length=64, default="platform_vendor")
    url = models.TextField(blank=True, null=True)
    details = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "hardware_registry_platform_vendors"

    def __str__(self) -> str:
        return self.id


class HardwareRegistryProcessor(models.Model):
    id = models.TextField(primary_key=True)
    type = models.CharField(max_length=64, default="soc")
    vendor = models.ForeignKey(
        HardwareRegistrySiliconVendor,
        db_column="vendor_id",
        on_delete=models.CASCADE,
        related_name="hardware_registry_processors",
    )
    url = models.TextField(blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    architecture = models.TextField(blank=True, null=True)
    cores = models.IntegerField(blank=True, null=True)
    max_clock_speed_mhz = models.IntegerField(blank=True, null=True)

    class Meta:
        db_table = "hardware_registry_processors"

    def __str__(self) -> str:
        return self.id


class HardwareRegistrySystemModule(models.Model):
    id = models.TextField(primary_key=True)
    type = models.CharField(max_length=64)
    vendor = models.ForeignKey(
        HardwareRegistryPlatformVendor,
        db_column="vendor_id",
        on_delete=models.CASCADE,
        related_name="hardware_registry_system_modules",
    )
    processor = models.ForeignKey(
        HardwareRegistryProcessor,
        db_column="processor_id",
        on_delete=models.CASCADE,
        related_name="hardware_registry_system_modules",
    )
    url = models.TextField(blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    form_factor = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "hardware_registry_system_modules"

    def __str__(self) -> str:
        return self.id


class HardwareRegistryPlatform(models.Model):
    id = models.TextField(primary_key=True)
    type = models.CharField(max_length=64)
    vendor = models.ForeignKey(
        HardwareRegistryPlatformVendor,
        db_column="vendor_id",
        on_delete=models.CASCADE,
        related_name="hardware_registry_platforms",
    )
    processor = models.ForeignKey(
        HardwareRegistryProcessor,
        db_column="processor_id",
        on_delete=models.CASCADE,
        related_name="hardware_registry_platforms",
    )
    system_module = models.ForeignKey(
        HardwareRegistrySystemModule,
        db_column="system_module_id",
        on_delete=models.CASCADE,
        related_name="hardware_registry_platforms",
        null=True,
        blank=True,
    )
    url = models.TextField(blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    form_factor = models.TextField(blank=True, null=True)
    compatible = ArrayField(models.TextField(), blank=True, null=True)

    class Meta:
        db_table = "hardware_registry_platforms"

    def __str__(self) -> str:
        return self.id


class RegzbotMessage(models.Model):
    """First regzbot report Message-ID for an issue. Later sends keep this row.

    confirmed_at stays empty until the tracking page returns HTTP 200.
    """

    issue_id = models.TextField(primary_key=True)
    message_id = models.TextField()
    confirmed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "regzbot_messages"


class HardwareRegistrySync(models.Model):
    """Last successful --index run. One row, id=1."""

    id = models.PositiveSmallIntegerField(primary_key=True)
    synced_at = models.DateTimeField()
    files = models.JSONField(default=list)

    class Meta:
        db_table = "hardware_registry_sync"

    def __str__(self) -> str:
        return str(self.synced_at)
