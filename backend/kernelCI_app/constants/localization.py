# This file implements a rough start for localization,
# but it doesn't implement the entire localization system.

from enum import StrEnum, _simple_enum


# TODO: replace this enum with a proper localization system
@_simple_enum(StrEnum)
class ClientStrings:
    """Simple class for storing basis for internationalization strings"""

    TREE_BUILDS_NO_RESULTS = "No builds available for this tree/branch/commit"
    TREE_NO_RESULTS = "No results available for this tree/branch/commit"
    TREE_COMMITS_HISTORY_NOT_FOUND = "History of tree commits not found"
    TREE_NOT_FOUND_IN_INTERVAL = "Tree not found in the given interval"
    TREE_REPORT_MIN_MAX_AGE = (
        "Minimum age can't be greater than or equal to the maximum age"
    )
    TEST_STATUS_HISTORY_NOT_FOUND = "Test status history not found"
    TEST_ISSUES_NOT_FOUND = "No issues were found for this test"
    TEST_NOT_FOUND = "Test not found"
    NO_TREES_FOUND = "No trees were found"
    PROXY_FETCH_FAILED = "Failed to fetch resource:"
    PROXY_INVALID_URL = "Invalid URL"
    PROXY_FORBIDDEN_DOMAIN = "Domain not allowed"
    PROXY_ERROR_FETCH = "Error fetching the resource"
    NO_ORIGIN_FOUND = "No origins found"
    LOG_TABLE_NOT_FOUND = "Table with id 'list' not found"
    LOG_TABLE_BODY_NOT_FOUND = "Table body not found"
    LOG_INVALID_TABLE_FORMAT = (
        "Invalid number of columns in table row (probably not a log website)"
    )
    LOG_NO_FILES_FOUND = "No log files found"
    ISSUE_NOT_FOUND = "Issue not found"
    NO_ISSUE_FOUND = "No issues found"
    INVALID_JSON_BODY = "Invalid body, request body must be a valid json string"
    INVALID_FILTERS = "Invalid filter key or value"
    ISSUE_EMPTY_LIST = "Invalid body, the issue list must not be empty"
    ISSUE_NO_EXTRA_DETAILS = (
        "No extra details found. Issue id has no incident or doesn't exist."
    )
    ISSUE_TESTS_NOT_FOUND = "No tests found for this issue"
    ISSUE_BUILDS_NOT_FOUND = "No builds found for this issue"
    NO_HARDWARE_FOUND = "No hardware found"
    NO_LABS_FOUND = "No labs found"
    LAB_NOT_FOUND = "Lab not found"
    HARDWARE_NOT_FOUND = "Hardware not found"
    HARDWARE_NO_COMMITS = "This hardware isn't associated with any commit"
    HARDWARE_TEST_NOT_FOUND = "No tests found for this hardware"
    INVALID_TIMESTAMP = (
        "startTimestampInSeconds and endTimestampInSeconds must be a Unix Timestamp"
    )
    HARDWARE_COMMIT_HISTORY_NOT_FOUND = "Commit history not found"
    HARDWARE_BUILDS_NOT_FOUND = "No builds found for this hardware"
    HARDWARE_BOOTS_NOT_FOUND = "No boots found for this hardware"
    BUILDS_TEST_NOT_FOUND = "No tests found for this build"
    BUILD_ISSUES_NOT_FOUND = "No issues found for this build"
    BUILD_DETAILS_NOT_FOUND = "Build not found"
    TREE_NOT_FOUND = "Tree not found."
    TREE_BRANCH_NOT_FOUND = "Branch not found."
    TREE_COMMIT_NOT_FOUND = "Commit not found."
    TREE_LATEST_DEFAULT_ORIGIN = "No origin was provided so it was defaulted to"
    METRICS_INVALID_INTERVAL = (
        "start_days_ago must be greater than end_days_ago to define a valid interval"
    )


@_simple_enum(StrEnum)
class DocStrings:
    DEFAULT_START_TS_DESCRIPTION = "Interval start timestamp in seconds for the results"
    DEFAULT_END_TS_DESCRIPTION = "Interval end timestamp in seconds for the results"
    DEFAULT_GIT_BRANCH_DESCRIPTION = "Git branch name of the tree"
    DEFAULT_FILTER_DESCRIPTION = (
        "Optional filter dictionary for additional query parameters"
    )
    DEFAULT_INTERVAL_DESCRIPTION = "Interval in days for the listing"
    METRICS_START_DAYS_AGO_DESCRIPTION = (
        "Inclusive UTC day offset for the start of a [start, end) metrics interval"
    )
    METRICS_END_DAYS_AGO_DESCRIPTION = (
        "Exclusive UTC day offset for the end of a [start, end) metrics interval"
    )
    DEFAULT_LISTING_STARTING_DATE_DESCRIPTION = (
        "Starting date to calculate the search interval."
        " Should be in ISO format such as 'YYYY-MM-DD HH:MM:SS'."
        " If None, defaults to 'NOW()'"
    )

    PROXY_URL_DESCRIPTION = "URL to the proxy"

    CHECKOUT_START_TIME_DESCRIPTION = "Start time of the checkout"
    COMMIT_HASH_PATH_DESCRIPTION = "Commit hash of the tree"
    TREE_NAME_PATH_DESCRIPTION = "Name of the tree"
    BUILD_ID_PATH_DESCRIPTION = "ID of the build"
    HARDWARE_ID_PATH_DESCRIPTION = (
        "ID of the hardware, as the name of the platform/compatible"
    )
    ISSUE_ID_PATH_DESCRIPTION = "ID of the issue"
    TEST_ID_PATH_DESCRIPTION = "ID of the test"

    LISTING_QUERY_ORIGIN_DESCRIPTION = "Origin filter"

    HARDWARE_DETAILS_ORIGIN_DESCRIPTION = (
        "Deprecated. Test origin, applied only when filter has no origin"
    )
    HARDWARE_DETAILS_SEL_COMMITS_DESCRIPTION = (
        "Dictionary mapping stable tree keys to selected commit hashes. "
        "Keys are the first 14 hexadecimal characters of SHA-256 over "
        "'tree_name|git_repository_branch|git_repository_url|origin', matching "
        "Tree.index values returned by the hardware details endpoints. "
        "Values are a git commit hash or 'head' to use the tree head commit. "
        "An empty object selects all trees with their head commits."
    )
    HARDWARE_DETAILS_TREE_INDEX_DESCRIPTION = (
        "Stable identifier for a tree, derived as the first 14 hexadecimal "
        "characters of SHA-256 over "
        "'tree_name|git_repository_branch|git_repository_url|origin'"
    )

    HARDWARE_LISTING_ORIGIN_DESCRIPTION = (
        "Origin of the checkout the hardware was tested from. "
        "Pass it empty to list every origin."
    )
    HARDWARE_LISTING_COMMITS_LIST_DESCRIPTION = (
        "Optional comma-separated git commit identifiers: full SHA(s) "
        "and/or tag strings that appear in checkout.git_commit_tags."
    )
    HARDWARE_REGISTRY_FILTER_DESCRIPTION = (
        "Registry value. Repeat the parameter to select more than one, since "
        "a platform id can hold a comma. Values in one field are OR; "
        "different fields are AND. A platform that is not in the registry "
        "matches only the platform filter, and only when no other registry "
        "field is set."
    )

    LAB_LISTING_ORIGIN_DESCRIPTION = "Origin of the lab results"

    ISSUE_DETAILS_VERSION_DESCRIPTION = "Issue version"

    ISSUE_EXTRA_ID_LIST_DESCRIPTION = "List of issue ids"

    LOG_DOWNLOADER_URL_DESCRIPTION = "URL of the log to be downloaded"

    TREE_COMMIT_ORIGIN_DESCRIPTION = "Origin to retrieve the tree commits"
    TREE_COMMIT_GIT_URL_DESCRIPTION = "Git repository URL to retrieve the tree commits"
    TREE_COMMIT_GIT_BRANCH_DESCRIPTION = "Git branch name to retrieve the tree commits"
    TREE_COMMIT_START_TS_DESCRIPTION = "Start time filter in seconds for tree commits"
    TREE_COMMIT_END_TS_DESCRIPTION = "End time filter in seconds for tree commits"

    TREE_LATEST_TREE_NAME_DESCRIPTION = "Name of the tree to retrieve tree information"
    TREE_LATEST_GIT_BRANCH_DESCRIPTION = "Git branch name to retrieve tree information"
    TREE_LATEST_COMMIT_HASH_DESCRIPTION = "Commit hash to retrieve tree information"
    TREE_LATEST_ORIGIN_DESCRIPTION = "Origin filter to retrieve tree information"

    TREE_LIST_COMMIT_HASH_DESCRIPTION = (
        "Comma-separated list of commit hashes to get history for"
    )

    TREE_QUERY_ORIGIN_DESCRIPTION = "Origin of the tree"
    TREE_QUERY_GIT_URL_DESCRIPTION = "Git repository URL of the tree"

    FULL_ENVIRONMENT_MISC_DESCRIPTION = (
        "When true, returns all fields from environment_misc instead of only platform"
    )

    STATUS_HISTORY_PATH_DESCRIPTION = "Test path filter"
    STATUS_HISTORY_ORIGIN_DESCRIPTION = "Origin filter to retrieve tests"
    STATUS_HISTORY_GIT_URL_DESCRIPTION = "Git repository URL to retrieve tests"
    STATUS_HISTORY_GIT_BRANCH_DESCRIPTION = "Git branch name to retrieve tests"
    STATUS_HISTORY_GROUP_SIZE_DESCRIPTION = (
        "The maximum amount of tests retrieved for the status history."
        " This affects the group's classification."
    )
    STATUS_HISTORY_PLATFORM_DESCRIPTION = "Platform filter to retrieve tests"
    STATUS_HISTORY_CURRENT_TEST_START_DESCRIPTION = (
        "Test start time filter to retrieve tests prior to it."
        " This field has priority over the test's timestamp."
    )
    STATUS_HISTORY_CONFIG_NAME_DESCRIPTION = "Config name filter to retrieve tests"
    STATUS_HISTORY_FIELD_TS_DESCRIPTION = (
        "Test timestamp filter to retrieve tests prior to it"
    )

    BUILD_STATUS_SUMMARY_DESCRIPTION = "Summary of build statuses"
    BOOT_STATUS_SUMMARY_DESCRIPTION = "Summary of boot test statuses"
    TEST_STATUS_SUMMARY_DESCRIPTION = "Summary of test statuses"

    REGRESSIONS_GROUP = "Regressions are grouped by hardware, config, and path."
    TREE_REPORT_PATH_DESCRIPTION = (
        "A list of test paths to query for. SQL Wildcard can be used."
    )
    TREE_REPORT_DASHBOARD_URL_DESCRIPTION = (
        "The dashboard url of this tree/branch/commit"
    )
    TREE_REPORT_POSSIBLE_REGRESSIONS_DESCRIPTION = (
        "History of tests that are possible regressions." + REGRESSIONS_GROUP
    )
    TREE_REPORT_FIXED_REGRESSIONS_DESCRIPTION = (
        "History of tests that are fixed regressions." + REGRESSIONS_GROUP
    )
    TREE_REPORT_UNSTABLE_TESTS_DESCRIPTION = (
        "History of tests that are unstable. " + REGRESSIONS_GROUP
    )
    TREE_REPORT_ISSUES_DESCRIPTION = "Issues information for this checkout."
    TREE_REPORT_BUILD_DESCRIPTION = (
        "Build issues found in this checkout,"
        " including both new and pre-existing issues."
    )
    TREE_REPORT_GROUP_SIZE_DESCRIPTION = (
        "Maximum number of entries to be retrieved in a test history."
        " A group size of at least two is required in order for tests to be classified."
    )
    TREE_REPORT_MAX_AGE = (
        "Maximum age for the queried checkout and related tests in hours"
    )
    TREE_REPORT_MIN_AGE = "Minimum age of the queried checkout in hours"
