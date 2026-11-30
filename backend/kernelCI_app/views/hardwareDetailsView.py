import json
from collections import defaultdict
from datetime import datetime
from http import HTTPStatus
from typing import Dict, List, Literal, Set

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.commonDetails import PossibleTabs
from kernelCI_app.helpers.errorHandling import hardware_absence_response
from kernelCI_app.helpers.filters import FilterParams
from kernelCI_app.helpers.hardwareDetails import (
    assign_default_record_values,
    decide_if_is_build_in_filter,
    decide_if_is_full_record_filtered_out,
    decide_if_is_test_in_filter,
    format_issue_summary_for_response,
    generate_build_summary_typed,
    generate_test_summary_typed,
    generate_tree_status_summary_dict,
    get_build_typed,
    get_filter_options,
    get_processed_issue_key,
    get_trees_with_selected_commit,
    get_validated_current_tree,
    handle_build,
    handle_test_history,
    handle_test_summary,
    handle_tree_status_summary,
    is_issue_processed,
    is_test_processed,
    listing_origin_args,
    mutate_properties_to_list,
    process_issue,
    set_trees_status_summary,
    unstable_parse_post_body,
)
from kernelCI_app.helpers.hardwareRegistry import get_first_hardware_registry
from kernelCI_app.queries.hardware import (
    get_hardware_build_data,
    get_hardware_details_data,
    get_hardware_trees_data,
    is_hardware_in_registry,
)
from kernelCI_app.typeModels.commonDetails import (
    BaseBuildSummary,
    BuildSummary,
    GlobalFilters,
    LocalFilters,
    Summary,
    TestArchSummaryItem,
)
from kernelCI_app.typeModels.commonOpenApiParameters import (
    HARDWARE_ID_PATH_PARAM,
)
from kernelCI_app.typeModels.hardwareDetails import (
    HardwareCommon,
    HardwareDetailsFilters,
    HardwareDetailsFullResponse,
    HardwareDetailsPostBody,
    HardwareTestHistoryItem,
    HardwareTestLocalFilters,
    PossibleTestType,
    Tree,
)
from kernelCI_app.utils import is_boot
from kernelCI_app.viewCommon import create_details_build_summary


# disable django csrf protection https://docs.djangoproject.com/en/5.0/ref/csrf/
# that protection is recommended for ‘unsafe’ methods (POST, PUT, and DELETE)
# but we are using POST here just to follow the convention to use the request body
# also the csrf protection require the usage of cookies which is not currently
# supported in this project
@method_decorator(csrf_exempt, name="dispatch")
class HardwareDetails(APIView):
    has_missing_resource = True

    def __init__(self):
        self.origin: str = None
        self.start_datetime: datetime = None
        self.end_datetime: datetime = None
        self.selected_commits: Dict[str, str] = None

        self.filters: FilterParams = None

        self.processed_builds = set()
        self.processed_tests = set()

        self.processed_issues: Dict[str, Set[str]] = {
            "build": set(),
            "boot": set(),
            "test": set(),
        }

        self.processed_compatibles: Set[str] = set()

        self.processed_architectures: dict[
            PossibleTabs, dict[str, TestArchSummaryItem]
        ] = {
            "build": {},
            "boot": {},
            "test": {},
        }

        self.builds = {
            "items": [],
            "issues": {},
            "failedWithUnknownIssues": 0,
        }

        # TODO: move this to a pydantic model, in a good synergy with TestSummary
        self.issue_dicts: dict[
            PossibleTabs, dict[Literal["issues", "failedWithUnknownIssues"], dict | int]
        ] = {
            "build": {
                "issues": {},
                "failedWithUnknownIssues": 0,
            },
            "boot": {
                "issues": {},
                "failedWithUnknownIssues": 0,
            },
            "test": {
                "issues": {},
                "failedWithUnknownIssues": 0,
            },
        }

        self.boot_history: list[HardwareTestHistoryItem] = []
        self.test_history: list[HardwareTestHistoryItem] = []
        self.boot_summary = generate_test_summary_typed()
        self.test_summary = generate_test_summary_typed()

        self.unfiltered_build_issues = set()
        self.unfiltered_boot_issues = set()
        self.unfiltered_test_issues = set()

        self.unfiltered_boot_platforms = set()
        self.unfiltered_test_platforms = set()

        self.global_configs = set()
        self.global_architectures = set()
        self.global_compilers = set()

        self.tree_status_summary = defaultdict(generate_tree_status_summary_dict)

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

        # TODO: move to a BuildSummary model and combine with self.builds above
        self.base_build_summary = BaseBuildSummary()

    def _process_test(self, record: dict) -> None:
        is_record_boot = is_boot(record["path"])
        test_type: PossibleTestType = "boot" if is_record_boot else "test"
        task_issue_summary = self.issue_dicts.get(test_type)

        is_test_processed_result = is_test_processed(
            record=record, processed_tests=self.processed_tests
        )
        is_issue_processed_result = is_issue_processed(
            record=record, processed_issues=self.processed_issues[test_type]
        )
        should_process_test = decide_if_is_test_in_filter(
            instance=self, test_type=test_type, record=record
        )

        if (
            should_process_test
            and not is_issue_processed_result
            and is_test_processed_result
        ):
            process_issue(
                record=record,
                task_issues_dict=task_issue_summary,
                issue_from="test",
            )
            processed_issue_key = get_processed_issue_key(record=record)
            self.processed_issues[test_type].add(processed_issue_key)

        if should_process_test and not is_test_processed_result:
            self.processed_tests.add(record["id"])
            task_history = self.boot_history if is_record_boot else self.test_history
            task_summary = self.boot_summary if is_record_boot else self.test_summary
            handle_test_history(
                record=record,
                task=task_history,
            )
            handle_test_summary(
                record=record,
                task=task_summary,
                issue_dict=task_issue_summary,
                processed_archs=self.processed_architectures[test_type],
            )

    def _process_build(self, record: Dict, tree_index: int) -> None:
        build = get_build_typed(record, tree_index)
        build_id = record["build_id"]

        should_process_build = decide_if_is_build_in_filter(
            instance=self,
            build=build,
            processed_builds=self.processed_builds,
            incident_test_id=record["incidents__test_id"],
            lab_id=record.get("build_lab_id"),
            use_lab_id="build_lab_id" in record,
        )

        if should_process_build:
            handle_build(instance=self, record=record, build=build)
            self.processed_builds.add(build_id)

    def _sanitize_records(
        self,
        records,
        trees: List[Tree],
        is_all_selected: bool,
        *,
        builds_only: bool = False,
    ) -> None:
        for record in records:
            current_tree = get_validated_current_tree(
                record=record, selected_trees=trees
            )
            if current_tree is None:
                continue

            assign_default_record_values(record)

            if record["environment_compatible"] is not None:
                self.processed_compatibles.update(record["environment_compatible"])

            tree_index = current_tree.index

            # Build-only rows have no test path. Status summary calls is_boot on it.
            # The tree status belongs to the commit shown next to it, not the window.
            if not builds_only and record["build__checkout__git_commit_hash"] == (
                current_tree.head_git_commit_hash or self.head_hashes[tree_index]
            ):
                handle_tree_status_summary(
                    record=record,
                    tree_status_summary=self.tree_status_summary,
                    tree_index=tree_index,
                    processed_builds=self.processed_builds,
                )

            is_record_filtered_out = decide_if_is_full_record_filtered_out(
                instance=self,
                record=record,
                current_tree=current_tree,
                is_all_selected=is_all_selected,
            )
            if is_record_filtered_out:
                continue

            if not builds_only:
                self._process_test(record=record)

            self._process_build(record, tree_index)

    def _format_processing_for_response(self):
        mutate_properties_to_list(self.builds, ["issues"])
        self.boot_summary.architectures = list(
            self.processed_architectures["boot"].values()
        )
        self.test_summary.architectures = list(
            self.processed_architectures["test"].values()
        )

        # TODO: change the current build summary from BaseBuildSummary to BuildSummary
        # For now it is not needed in this function since we are collecting build issue summary separetely
        format_issue_summary_for_response(
            builds_summary=generate_build_summary_typed(),
            boots_summary=self.boot_summary,
            tests_summary=self.test_summary,
            issue_dicts=self.issue_dicts,
        )

    # Using post to receive a body request
    @extend_schema(
        parameters=[HARDWARE_ID_PATH_PARAM],
        responses=HardwareDetailsFullResponse,
        request=HardwareDetailsPostBody,
        methods=["POST"],
    )
    def post(self, request, hardware_id) -> Response:
        try:
            unstable_parse_post_body(instance=self, request=request)
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.BAD_REQUEST)
        except json.JSONDecodeError:
            return Response(
                data={"error": ClientStrings.INVALID_JSON_BODY},
                status=HTTPStatus.BAD_REQUEST,
            )
        except (ValueError, TypeError):
            return Response(
                data={"error": ClientStrings.INVALID_TIMESTAMP},
                status=HTTPStatus.BAD_REQUEST,
            )

        origins = listing_origin_args(self)
        trees = get_hardware_trees_data(
            hardware_id=hardware_id,
            start_datetime=self.start_datetime,
            end_datetime=self.end_datetime,
            checkout_origins=origins["checkout_origins"],
        )

        if len(trees) == 0:
            absence = hardware_absence_response(
                request, hardware_id, ClientStrings.HARDWARE_NO_COMMITS
            )
            if absence is not None:
                return absence

        trees_with_selected_commits = get_trees_with_selected_commit(
            trees=trees, selected_commits=self.selected_commits
        )
        self.head_hashes = {tree.index: tree.head_git_commit_hash for tree in trees}

        records = get_hardware_details_data(
            hardware_id=hardware_id,
            trees_with_selected_commits=trees_with_selected_commits,
            start_datetime=self.start_datetime,
            end_datetime=self.end_datetime,
            test_origins=origins["test_origins"],
            checkout_origins=origins["checkout_origins"],
        )
        build_records = get_hardware_build_data(
            hardware_id=hardware_id,
            trees_with_selected_commits=trees_with_selected_commits,
            start_datetime=self.start_datetime,
            end_datetime=self.end_datetime,
            build_origins=origins["build_origins"],
            checkout_origins=origins["checkout_origins"],
        )

        if len(records) == 0 and len(build_records) == 0:
            absence = hardware_absence_response(
                request, hardware_id, ClientStrings.HARDWARE_NOT_FOUND
            )
            if absence is not None:
                return absence

        is_all_selected = len(self.selected_commits) == 0

        self._sanitize_records(records, trees_with_selected_commits, is_all_selected)
        self._sanitize_records(
            build_records,
            trees_with_selected_commits,
            is_all_selected,
            builds_only=True,
        )

        self.base_build_summary = create_details_build_summary(self.builds["items"])
        self._format_processing_for_response()

        self.unfiltered_uncategorized_issue_flags: Dict[PossibleTabs, bool] = {
            "build": False,
            "boot": False,
            "test": False,
        }

        get_filter_options(
            instance=self,
            records=records,
            selected_trees=trees_with_selected_commits,
            is_all_selected=is_all_selected,
        )

        set_trees_status_summary(
            trees=trees, tree_status_summary=self.tree_status_summary
        )

        try:
            valid_response = HardwareDetailsFullResponse(
                builds=self.builds["items"],
                boots=self.boot_history,
                tests=self.test_history,
                summary=Summary(
                    builds=BuildSummary(
                        status=self.base_build_summary.status,
                        origins=self.base_build_summary.origins,
                        architectures=self.base_build_summary.architectures,
                        configs=self.base_build_summary.configs,
                        issues=self.builds["issues"],
                        unknown_issues=self.builds["failedWithUnknownIssues"],
                        labs=self.base_build_summary.labs,
                    ),
                    boots=self.boot_summary,
                    tests=self.test_summary,
                ),
                filters=HardwareDetailsFilters(
                    all=GlobalFilters(
                        configs=self.global_configs,
                        architectures=self.global_architectures,
                        compilers=self.global_compilers,
                    ),
                    builds=LocalFilters(
                        issues=list(self.unfiltered_build_issues),
                        has_unknown_issue=self.unfiltered_uncategorized_issue_flags[
                            "build"
                        ],
                        origins=sorted(self.unfiltered_origins["build"]),
                        labs=self.unfiltered_labs["build"],
                    ),
                    boots=HardwareTestLocalFilters(
                        issues=list(self.unfiltered_boot_issues),
                        platforms=list(self.unfiltered_boot_platforms),
                        has_unknown_issue=self.unfiltered_uncategorized_issue_flags[
                            "boot"
                        ],
                        origins=sorted(self.unfiltered_origins["boot"]),
                        labs=self.unfiltered_labs["boot"],
                    ),
                    tests=HardwareTestLocalFilters(
                        issues=list(self.unfiltered_test_issues),
                        platforms=list(self.unfiltered_test_platforms),
                        has_unknown_issue=self.unfiltered_uncategorized_issue_flags[
                            "test"
                        ],
                        origins=sorted(self.unfiltered_origins["test"]),
                        labs=self.unfiltered_labs["test"],
                    ),
                ),
                common=HardwareCommon(
                    trees=trees,
                    compatibles=list(self.processed_compatibles - {hardware_id}),
                    in_registry=is_hardware_in_registry(hardware_id),
                    registry=get_first_hardware_registry(
                        [hardware_id, *sorted(self.processed_compatibles)]
                    ),
                ),
            )
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(valid_response.model_dump())
