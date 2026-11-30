from collections import defaultdict
from http import HTTPStatus
from typing import Any, Dict, Optional

from django.http import HttpRequest
from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.general import (
    DEFAULT_ORIGIN,
    MAESTRO_DUMMY_BUILD_PREFIX,
)
from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.commonDetails import PossibleTabs
from kernelCI_app.helpers.discordWebhook import send_discord_notification
from kernelCI_app.helpers.errorHandling import (
    create_api_error_response,
    missing_tree,
    version_at_least,
)
from kernelCI_app.helpers.filters import FilterParams
from kernelCI_app.helpers.hardwareDetails import generate_test_summary_typed
from kernelCI_app.helpers.logger import create_endpoint_notification, out
from kernelCI_app.helpers.treeDetails import (
    call_based_on_compatible_and_misc_platform,
    decide_if_is_boot_filtered_out,
    decide_if_is_build_filtered_out,
    decide_if_is_full_row_filtered_out,
    decide_if_is_test_filtered_out,
    get_build,
    get_current_row_data,
    process_boots_summary,
    process_builds_issue,
    process_filters,
    process_test_summary,
    process_tests_issue,
    process_tree_url,
)
from kernelCI_app.helpers.treeDetailsRollup import (
    normalize_build_dict,
    process_build_filters,
    process_rollup_filters,
    process_rollup_issues,
    process_rollup_summary,
    rollup_test_or_boot_filtered_out,
)
from kernelCI_app.queries.tree import (
    get_tree_details_builds,
    get_tree_details_data,
    get_tree_details_rollup,
)
from kernelCI_app.typeModels.commonDetails import (
    BaseBuildSummary,
    BuildSummary,
    DetailsFilters,
    GlobalFilters,
    LocalFilters,
    Summary,
    TestSummary,
)
from kernelCI_app.typeModels.commonOpenApiParameters import (
    COMMIT_HASH_PATH_PARAM,
    GIT_BRANCH_PATH_PARAM,
    TREE_NAME_PATH_PARAM,
)
from kernelCI_app.typeModels.issues import IssueDict
from kernelCI_app.typeModels.treeDetails import (
    DirectTreeQueryParameters,
    SummaryResponse,
    SummaryResponseOrError,
    TreeCommon,
    TreeQueryParameters,
)
from kernelCI_app.utils import convert_issues_dict_to_list_typed, is_boot
from kernelCI_app.viewCommon import create_details_build_summary


class BaseTreeDetailsSummary(APIView):
    has_missing_resource = True

    def __init__(self):
        self.filters = None

        self.testStatusSummary = {}
        self.test_configs = {}
        self.testPlatformsWithErrors = set()
        self.testFailReasons = {}
        self.test_arch_summary = {}
        self.testIssues = []
        self.testEnvironmentCompatible = defaultdict(lambda: defaultdict(int))
        self.testEnvironmentMisc = defaultdict(lambda: defaultdict(int))
        self.bootStatusSummary = {}
        self.bootConfigs = {}
        self.bootPlatformsFailing = set()
        self.bootFailReasons = {}
        self.bootArchSummary = {}
        self.bootIssues = []
        self.bootEnvironmentCompatible = defaultdict(lambda: defaultdict(int))
        self.bootEnvironmentMisc = defaultdict(lambda: defaultdict(int))
        self.hardwareUsed = set()
        self.failed_tests_with_unknown_issues = 0
        self.failed_boots_with_unknown_issues = 0
        self.builds = []
        self.processed_builds = set()
        self.build_issues = []
        self.failed_builds_with_unknown_issues = 0
        self.tree_url = ""
        self.git_commit_tags = []

        self.build_issues_dict: IssueDict = {}
        self.boot_issues_dict: IssueDict = {}
        self.test_issues_dict: IssueDict = {}

        self.global_configs = set()
        self.global_architectures = set()
        self.global_compilers = set()
        self.unfiltered_test_issues = set()
        self.unfiltered_boot_issues = set()
        self.unfiltered_build_issues = set()
        self.unfiltered_uncategorized_issue_flags: Dict[PossibleTabs, bool] = {
            "build": False,
            "boot": False,
            "test": False,
        }

        self.unfiltered_origins: dict[PossibleTabs, set[str]] = {
            "build": set(),
            "boot": set(),
            "test": set(),
        }

        self.unfiltered_labs: dict[PossibleTabs, set[str]] = {
            "build": set(),
            "boot": set(),
            "test": set(),
        }

        # TODO: move to a BuildSummary model and combine with the other fields above
        self.base_build_summary = BaseBuildSummary(labs={})

        # TODO: move to a TestSummary model and combine with the other fields above
        self.test_summary: dict[str, Any] = {"origins": {}}
        self.test_summary_typed: TestSummary = generate_test_summary_typed()

        self.boot_summary: dict[str, Any] = {"origins": {}}
        self.boot_summary_typed: TestSummary = generate_test_summary_typed()

    def _process_builds(self, row_data):
        build_id = row_data["build_id"]

        if decide_if_is_build_filtered_out(self, row_data):
            return

        process_builds_issue(instance=self, row_data=row_data)

        if build_id in self.processed_builds:
            return

        self.processed_builds.add(build_id)
        self.builds.append(get_build(row_data))

    def _sanitize_builds_rows(self, builds_rows: list[dict]) -> None:
        for row_dict in builds_rows:
            row_data = normalize_build_dict(row_dict)

            if not self.git_commit_tags:
                self.git_commit_tags = row_data.get("checkout_git_commit_tags", [])

            process_tree_url(self, row_data)
            process_build_filters(self, row_data)

            if self.filters.is_record_filtered_out(
                architecture=row_data["build_architecture"],
                compiler=row_data["build_compiler"],
                config_name=row_data["build_config_name"],
            ):
                continue

            build_id = row_data.get("build_id")
            if build_id is not None and not build_id.startswith(
                MAESTRO_DUMMY_BUILD_PREFIX
            ):
                self._process_builds(row_data)

        self.base_build_summary = create_details_build_summary(self.builds)
        self.build_issues = convert_issues_dict_to_list_typed(
            issues_dict=self.build_issues_dict
        )

    def _sanitize_rollup_rows(self, rollup_rows: list[dict]) -> None:
        for row_dict in rollup_rows:
            self.hardwareUsed.add(row_dict["hardware_key"])

            process_rollup_filters(self, row_dict)

            if self.filters.is_record_filtered_out(
                hardwares=[row_dict["hardware_key"]],
                architecture=row_dict["build_architecture"],
                compiler=row_dict["build_compiler"],
                config_name=row_dict["build_config_name"],
            ):
                continue

            is_boot_row = row_dict["is_boot"]

            if rollup_test_or_boot_filtered_out(
                self, row_dict=row_dict, is_boot_row=is_boot_row
            ):
                continue

            process_rollup_issues(self, row_dict=row_dict, is_boot_row=is_boot_row)
            process_rollup_summary(self, row_dict=row_dict, is_boot_row=is_boot_row)

        self.bootIssues = convert_issues_dict_to_list_typed(
            issues_dict=self.boot_issues_dict
        )
        self.testIssues = convert_issues_dict_to_list_typed(
            issues_dict=self.test_issues_dict
        )

    def _sanitize_test_rows_legacy(self, rows: list[tuple]) -> None:
        """Process legacy test/boot rows when rollup data is not available.

        This method processes only test/boot rows from the legacy get_tree_details_data()
        query. Builds are already handled by _sanitize_builds_rows().

        Modeled after BaseTreeDetails._sanitize_rows() but without:
        - _process_builds() calls (builds already handled)
        - testHistory/bootHistory tracking (summary endpoint doesn't return individual test items)
        - git_commit_tags assignment (already set by _sanitize_builds_rows)
        - process_tree_url call (already set by _sanitize_builds_rows)
        """
        processed_tests: set[str] = set()  # local dedup set

        for row in rows:
            row_data = get_current_row_data(row)

            call_based_on_compatible_and_misc_platform(row_data, self.hardwareUsed.add)
            process_filters(self, row_data, skip_build_filters=True)

            if decide_if_is_full_row_filtered_out(self, row_data):
                continue

            if row_data["test_id"] is None:
                continue

            test_id = row_data["test_id"]

            if is_boot(row_data["test_path"]):
                if decide_if_is_boot_filtered_out(self, row_data):
                    continue
                process_tests_issue(instance=self, row_data=row_data, is_boot=True)
                if test_id not in processed_tests:
                    processed_tests.add(test_id)
                    process_boots_summary(self, row_data)
            else:
                if decide_if_is_test_filtered_out(self, row_data):
                    continue
                process_tests_issue(instance=self, row_data=row_data)
                if test_id not in processed_tests:
                    processed_tests.add(test_id)
                    process_test_summary(self, row_data)

        self.bootIssues = convert_issues_dict_to_list_typed(
            issues_dict=self.boot_issues_dict
        )
        self.testIssues = convert_issues_dict_to_list_typed(
            issues_dict=self.test_issues_dict
        )

    def _should_fallback_to_legacy_tests(self) -> bool:
        """Rollup rows cannot evaluate path filters with test-level precision.

        tree_tests_rollup stores only `path_group` (first path segment). When a
        path filter is present, summary correctness requires raw test rows.
        """
        return bool(
            self.filters.filterTestPath
            or self.filters.filterBootPath
            or self.filters.filter_labs["boot"]
            or self.filters.filter_labs["test"]
        )

    def get(
        self,
        request: HttpRequest,
        commit_hash: Optional[str],
        tree_name: Optional[str] = None,
        git_branch: Optional[str] = None,
    ) -> Response:
        origin_param = request.GET.get("origin", DEFAULT_ORIGIN)
        git_url_param = request.GET.get("git_url")
        git_branch_param = (
            git_branch if git_branch is not None else request.GET.get("git_branch")
        )

        self.filters = FilterParams(request)
        query_params = {
            "origin_param": origin_param,
            "git_url_param": git_url_param,
            "git_branch_param": git_branch_param,
            "commit_hash": commit_hash,
            "tree_name": tree_name,
        }

        builds_rows = get_tree_details_builds(**query_params)
        rollup_rows = get_tree_details_rollup(**query_params)

        if not builds_rows and not rollup_rows:
            missing = missing_tree(
                request,
                origin=origin_param,
                tree_name=tree_name,
                git_branch=git_branch_param,
                commit_hash=commit_hash,
                git_url=git_url_param,
            )
            if missing is not None:
                return missing
            if not version_at_least(request):
                return create_api_error_response(
                    error_message=ClientStrings.TREE_NO_RESULTS,
                    status_code=HTTPStatus.OK,
                )

        if not builds_rows:
            notification = create_endpoint_notification(
                message="Found checkout without builds",
                request=request,
            )
            send_discord_notification(content=notification)
            if not version_at_least(request):
                return create_api_error_response(
                    error_message=ClientStrings.TREE_BUILDS_NO_RESULTS,
                    status_code=HTTPStatus.OK,
                )

        self._sanitize_builds_rows(builds_rows or [])

        should_fallback_to_legacy = self._should_fallback_to_legacy_tests()

        # We only use the rollup rows if they exist and we have no other constraints
        if rollup_rows and not should_fallback_to_legacy:
            self._sanitize_rollup_rows(rollup_rows)
        else:
            if should_fallback_to_legacy:
                out(
                    f"Path filter detected for commit {commit_hash} "
                    f"(origin={origin_param}, tree={tree_name}, git_url={git_url_param}), "
                    "falling back to legacy query for accurate test/boot summary"
                )
            else:
                out(
                    f"Rollup data empty for commit {commit_hash} "
                    f"(origin={origin_param}, tree={tree_name}, git_url={git_url_param}), "
                    f"falling back to legacy query"
                )
            legacy_rows = get_tree_details_data(
                origin_param=origin_param,
                git_url_param=git_url_param,
                tree_name=tree_name,
                git_branch_param=git_branch_param,
                commit_hash=commit_hash,
            )
            if legacy_rows:
                self._sanitize_test_rows_legacy(legacy_rows)

        try:
            valid_response = SummaryResponse(
                common=TreeCommon(
                    tree_url=self.tree_url,
                    hardware=list(self.hardwareUsed),
                    git_commit_tags=self.git_commit_tags,
                ),
                summary=Summary(
                    builds=BuildSummary(
                        **self.base_build_summary.model_dump(),
                        issues=self.build_issues,
                        unknown_issues=self.failed_builds_with_unknown_issues,
                    ),
                    boots=TestSummary(
                        status=self.bootStatusSummary,
                        origins=self.boot_summary["origins"],
                        architectures=list(self.bootArchSummary.values()),
                        configs=self.bootConfigs,
                        issues=self.bootIssues,
                        unknown_issues=self.failed_boots_with_unknown_issues,
                        environment_compatible=self.bootEnvironmentCompatible,
                        environment_misc=self.bootEnvironmentMisc,
                        fail_reasons=self.bootFailReasons,
                        failed_platforms=list(self.bootPlatformsFailing),
                        labs=self.boot_summary_typed.labs,
                    ),
                    tests=TestSummary(
                        status=self.testStatusSummary,
                        origins=self.test_summary["origins"],
                        architectures=list(self.test_arch_summary.values()),
                        configs=self.test_configs,
                        issues=self.testIssues,
                        unknown_issues=self.failed_tests_with_unknown_issues,
                        environment_compatible=self.testEnvironmentCompatible,
                        environment_misc=self.testEnvironmentMisc,
                        fail_reasons=self.testFailReasons,
                        failed_platforms=list(self.testPlatformsWithErrors),
                        labs=self.test_summary_typed.labs,
                    ),
                ),
                filters=DetailsFilters(
                    all=GlobalFilters(
                        configs=list(self.global_configs),
                        architectures=list(self.global_architectures),
                        compilers=list(self.global_compilers),
                    ),
                    builds=LocalFilters(
                        issues=list(self.unfiltered_build_issues),
                        has_unknown_issue=self.unfiltered_uncategorized_issue_flags[
                            "build"
                        ],
                        origins=sorted(self.unfiltered_origins["build"]),
                        labs=self.unfiltered_labs["build"],
                    ),
                    boots=LocalFilters(
                        issues=list(self.unfiltered_boot_issues),
                        has_unknown_issue=self.unfiltered_uncategorized_issue_flags[
                            "boot"
                        ],
                        origins=sorted(self.unfiltered_origins["boot"]),
                        labs=self.unfiltered_labs["boot"],
                    ),
                    tests=LocalFilters(
                        issues=list(self.unfiltered_test_issues),
                        has_unknown_issue=self.unfiltered_uncategorized_issue_flags[
                            "test"
                        ],
                        origins=sorted(self.unfiltered_origins["test"]),
                        labs=self.unfiltered_labs["test"],
                    ),
                ),
            )
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(valid_response.model_dump())


class TreeDetailsSummaryDirect(BaseTreeDetailsSummary):
    @extend_schema(
        responses=SummaryResponseOrError,
        parameters=[
            COMMIT_HASH_PATH_PARAM,
            TREE_NAME_PATH_PARAM,
            GIT_BRANCH_PATH_PARAM,
            DirectTreeQueryParameters,
        ],
        methods=["GET"],
    )
    def get(
        self,
        request: HttpRequest,
        commit_hash: str,
        tree_name: str,
        git_branch: str,
    ) -> Response:
        return super().get(
            request=request,
            commit_hash=commit_hash,
            tree_name=tree_name,
            git_branch=git_branch,
        )


class TreeDetailsSummary(BaseTreeDetailsSummary):
    @extend_schema(
        responses=SummaryResponseOrError,
        parameters=[COMMIT_HASH_PATH_PARAM, TreeQueryParameters],
        methods=["GET"],
    )
    def get(self, request, commit_hash: str) -> Response:
        return super().get(request=request, commit_hash=commit_hash)
