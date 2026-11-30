from collections import defaultdict
from http import HTTPStatus
from typing import Any, Dict, List, Optional

from django.http import HttpRequest
from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.general import DEFAULT_ORIGIN, MAESTRO_DUMMY_BUILD_PREFIX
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
from kernelCI_app.helpers.logger import create_endpoint_notification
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
from kernelCI_app.queries.tree import get_tree_details_data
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
from kernelCI_app.typeModels.issues import Issue, IssueDict
from kernelCI_app.typeModels.treeDetails import (
    DirectTreeQueryParameters,
    TreeCommon,
    TreeDetailsFullResponse,
    TreeDetailsFullResponseOrError,
    TreeQueryParameters,
)
from kernelCI_app.utils import convert_issues_dict_to_list_typed, is_boot
from kernelCI_app.viewCommon import create_details_build_summary


class BaseTreeDetails(APIView):
    has_missing_resource = True

    def __init__(self):
        self.processedTests = set()
        self.filters = None

        self.testStatusSummary = {}
        self.testHistory = []
        self.test_configs = {}
        self.testPlatformsWithErrors = set()
        self.testFailReasons = {}
        self.test_arch_summary = {}
        self.testIssues: List[Issue] = []
        self.testEnvironmentCompatible = defaultdict(lambda: defaultdict(int))
        self.testEnvironmentMisc = defaultdict(lambda: defaultdict(int))
        self.bootHistory = []
        self.bootStatusSummary = {}
        self.bootConfigs = {}
        self.bootPlatformsFailing = set()
        self.bootFailReasons = {}
        self.bootArchSummary = {}
        self.bootIssues: List[Issue] = []
        self.bootEnvironmentCompatible = defaultdict(lambda: defaultdict(int))
        self.bootEnvironmentMisc = defaultdict(lambda: defaultdict(int))
        self.hardwareUsed = set()
        self.failed_tests_with_unknown_issues = 0
        self.failed_boots_with_unknown_issues = 0
        self.builds = []
        self.processed_builds = set()
        self.build_issues: List[Issue] = []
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

        self.unfiltered_labs: dict[PossibleTabs, set[Optional[str]]] = {
            "build": set(),
            "boot": set(),
            "test": set(),
        }

        # TODO: move to a BuildSummary model and combine with the other fields above
        self.base_build_summary = BaseBuildSummary()

        # TODO: move to a TestSummary model and combine with the other fields above
        self.test_summary: dict[str, Any] = {"origins": {}}
        self.test_summary_typed: TestSummary = generate_test_summary_typed()

        self.boot_summary: dict[str, Any] = {"origins": {}}
        self.boot_summary_typed: TestSummary = generate_test_summary_typed()

    def _process_boots_test(self, row_data):
        test_id = row_data["test_id"]
        history_item = row_data["history_item"]

        if decide_if_is_boot_filtered_out(self, row_data):
            return

        process_tests_issue(instance=self, row_data=row_data, is_boot=True)

        if test_id in self.processedTests:
            return
        self.processedTests.add(test_id)
        self.bootHistory.append(history_item)
        process_boots_summary(self, row_data)

    def _process_non_boots_test(self, row_data):
        test_id = row_data["test_id"]
        history_item = row_data["history_item"]

        if decide_if_is_test_filtered_out(self, row_data):
            return

        process_tests_issue(instance=self, row_data=row_data)

        if test_id in self.processedTests:
            return

        self.processedTests.add(test_id)
        self.testHistory.append(history_item)
        process_test_summary(self, row_data)

    def _process_builds(self, row_data):
        build_id = row_data["build_id"]

        if decide_if_is_build_filtered_out(self, row_data):
            return

        process_builds_issue(instance=self, row_data=row_data)

        if build_id in self.processed_builds:
            return

        self.processed_builds.add(build_id)

        self.builds.append(get_build(row_data))

    def _sanitize_rows(self, rows):
        first_iteration = True
        for row in rows:
            row_data = get_current_row_data(row)
            if first_iteration is True:
                self.git_commit_tags = row_data["checkout_git_commit_tags"]
                first_iteration = False

            call_based_on_compatible_and_misc_platform(row_data, self.hardwareUsed.add)

            process_tree_url(self, row_data)
            process_filters(self, row_data)

            is_record_filter_out = decide_if_is_full_row_filtered_out(self, row_data)

            if is_record_filter_out:
                continue

            if row_data["build_id"] is not None and not row_data["build_id"].startswith(
                MAESTRO_DUMMY_BUILD_PREFIX
            ):
                self._process_builds(row_data)

            if row_data["test_id"] is None:
                continue

            if is_boot(row_data["test_path"]):
                self._process_boots_test(row_data)
            else:
                self._process_non_boots_test(row_data)

        self.base_build_summary = create_details_build_summary(self.builds)
        self.build_issues = convert_issues_dict_to_list_typed(
            issues_dict=self.build_issues_dict
        )
        self.bootIssues = convert_issues_dict_to_list_typed(
            issues_dict=self.boot_issues_dict
        )
        self.testIssues = convert_issues_dict_to_list_typed(
            issues_dict=self.test_issues_dict
        )

    def get(
        self,
        request: HttpRequest,
        commit_hash: Optional[str],
        tree_name: Optional[str] = None,
        git_branch: Optional[str] = None,
    ):
        origin_param = request.GET.get("origin", DEFAULT_ORIGIN)
        git_url_param = request.GET.get("git_url")
        git_branch_param = (
            git_branch if git_branch is not None else request.GET.get("git_branch")
        )
        # It is possible to arrive here from the shortcut endpoints.
        # In that case, both tree_name and branch won't be null;
        # besides, it won't be possible to differentiate the reason why the git_url might be None:
        # if it is because the tree has it as null, or if it is because we came from the short url.
        # However, since the tree_name should be tied to the git_url,
        # filtering just by tree_name and branch in those cases should be enough.

        self.filters = FilterParams(request)
        rows = get_tree_details_data(
            origin_param=origin_param,
            git_url_param=git_url_param,
            tree_name=tree_name,
            git_branch_param=git_branch_param,
            commit_hash=commit_hash,
        )

        if len(rows) == 0:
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

        if len(rows) == 1:
            row_data = get_current_row_data(current_row=rows[0])
            if row_data["build_id"] is None:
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

        self._sanitize_rows(rows)

        try:
            valid_response = TreeDetailsFullResponse(
                builds=self.builds,
                boots=self.bootHistory,
                tests=self.testHistory,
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
                common=TreeCommon(
                    hardware=list(self.hardwareUsed),
                    tree_url=self.tree_url,
                    git_commit_tags=self.git_commit_tags,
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


class TreeDetailsDirect(BaseTreeDetails):
    @extend_schema(
        responses=TreeDetailsFullResponseOrError,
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
    ):
        return super().get(
            request=request,
            commit_hash=commit_hash,
            tree_name=tree_name,
            git_branch=git_branch,
        )


class TreeDetails(BaseTreeDetails):
    @extend_schema(
        responses=TreeDetailsFullResponseOrError,
        parameters=[COMMIT_HASH_PATH_PARAM, TreeQueryParameters],
        methods=["GET"],
    )
    def get(self, request, commit_hash: str):
        return super().get(request=request, commit_hash=commit_hash)
