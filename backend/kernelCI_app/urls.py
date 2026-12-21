from django.conf import settings
from django.urls import path
from django.views.decorators.cache import cache_page
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from kernelCI_app import views


def view_cache(view, timeout: int = settings.CACHE_TIMEOUT, *, key_prefix=None):
    return cache_page(timeout, key_prefix=key_prefix)(view.as_view())


# Issue pages combine several readers. Keep cached responses separate at each rollout step.
issue_cache_prefix = (
    "-".join(
        flag
        for flag in (
            "LISTING",
            "SEEN",
            "FIRST_GOOD_CHECKOUTS",
            "NEXT_CHECKOUT",
            "TREES",
        )
        if getattr(settings, f"USE_FACT_ISSUE_{flag}")
    )
    or None
)


urlpatterns = [
    path(
        "test/status-history",
        view_cache(
            views.TestStatusHistory,
            key_prefix="facts" if settings.USE_FACT_TEST_STATUS_HISTORY else None,
        ),
        name="testStatusHistory",
    ),
    path(
        "test/<str:test_id>",
        view_cache(
            views.TestDetails,
            key_prefix="facts" if settings.USE_FACT_TEST_DETAILS else None,
        ),
        name="testDetails",
    ),
    path("tree/", view_cache(views.TreeView), name="tree"),
    path(
        "tree/<str:commit_hash>/full",
        views.TreeDetails.as_view(),
        name="treeDetailsView",
    ),
    path(
        "tree/<str:commit_hash>/summary",
        views.TreeDetailsSummary.as_view(),
        name="treeDetailsSummaryView",
    ),
    path(
        "tree/<str:commit_hash>/builds",
        views.TreeDetailsBuilds.as_view(),
        name="treeDetailsBuildsView",
    ),
    path(
        "tree/<str:commit_hash>/boots",
        views.TreeDetailsBoots.as_view(),
        name="treeDetailsBootsView",
    ),
    path(
        "tree/<str:commit_hash>/tests",
        views.TreeDetailsTests.as_view(),
        name="treeDetailsTestsView",
    ),
    path(
        "tree/<str:commit_hash>/commits",
        view_cache(views.TreeCommitsHistory),
        name="treeCommits",
    ),
    path(
        "tree/commits-history",
        view_cache(views.TreeCommitsHistoryList),
        name="treeCommitsHistory",
    ),
    path(
        "tree/<str:tree_name>/<str:git_branch>/commits",
        view_cache(views.TreeCommitsListView),
        name="treeCommitsList",
    ),
    # Compare routes must come before .../<commit_hash>/boots|builds (else commit_hash="compare")
    path(
        "tree/<str:tree_name>/<path:git_branch>/compare/boots",
        view_cache(views.TreeDetailsBootsCompare),
        name="treeDetailsBootsCompareView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/compare/tests",
        view_cache(views.TreeDetailsTestsCompare),
        name="treeDetailsTestsCompareView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/compare/builds",
        view_cache(views.TreeCompareBuildsView),
        name="treeCompareBuilds",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/compare",
        view_cache(views.TreeCompareView),
        name="treeCompare",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/<str:commit_hash>/commits",
        view_cache(views.TreeCommitsHistoryDirect),
        name="treeCommitsDirectView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/<str:commit_hash>/boots",
        views.TreeDetailsBootsDirect.as_view(),
        name="treeDetailsBootsDirectView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/<str:commit_hash>/builds",
        views.TreeDetailsBuildsDirect.as_view(),
        name="treeDetailsBuildsDirectView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/<str:commit_hash>/full",
        views.TreeDetailsDirect.as_view(),
        name="treeDetailsDirectView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/<str:commit_hash>/summary",
        views.TreeDetailsSummaryDirect.as_view(),
        name="treeDetailsDirectSummaryView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>/<str:commit_hash>/tests",
        views.TreeDetailsTestsDirect.as_view(),
        name="treeDetailsTestsDirectView",
    ),
    path(
        "tree/<str:tree_name>/<path:git_branch>",
        view_cache(views.TreeLatest),
        name="treeLatest",
    ),
    path("build/<str:build_id>", view_cache(views.BuildDetails), name="buildDetails"),
    path("build/<str:build_id>/tests", view_cache(views.BuildTests), name="buildTests"),
    path(
        "build/<str:build_id>/issues",
        view_cache(views.BuildIssuesView),
        name="buildIssues",
    ),
    path(
        "test/<str:test_id>/issues",
        view_cache(views.TestIssuesView),
        name="testIssues",
    ),
    path("log-downloader/", view_cache(views.LogDownloaderView), name="logDownloader"),
    path(
        "hardware/selectors/",
        view_cache(views.HardwareSelectorsView),
        name="hardwareSelectors",
    ),
    path(
        "hardware/registry-sync/",
        views.HardwareRegistrySyncView.as_view(),
        name="hardwareRegistrySync",
    ),
    path(
        "hardware/filters/",
        view_cache(views.HardwareFiltersView),
        name="hardwareFilters",
    ),
    path(
        "hardware/registry-filters/",
        view_cache(views.HardwareRegistryFiltersView),
        name="hardwareRegistryFilters",
    ),
    path(
        "hardware/<str:hardware_id>",
        view_cache(views.HardwareDetails),
        name="hardwareDetails",
    ),
    path(
        "hardware/<str:hardware_id>/builds",
        view_cache(views.HardwareDetailsBuilds),
        name="hardwareDetailsBuilds",
    ),
    path(
        "hardware/<str:hardware_id>/commit-history",
        view_cache(views.HardwareDetailsCommitHistoryView),
        name="hardwareDetailsCommitHistory",
    ),
    path(
        "hardware/<str:hardware_id>/boots",
        views.HardwareDetailsBoots.as_view(),
        name="hardwareDetailsBoots",
    ),
    path(
        "hardware/<str:hardware_id>/summary",
        views.HardwareDetailsSummary.as_view(),
        name="hardwareDetailsSummary",
    ),
    path(
        "hardware/<str:hardware_id>/tests",
        views.HardwareDetailsTests.as_view(),
        name="hardwareDetailsTests",
    ),
    path("hardware/", view_cache(views.HardwareView), name="hardware"),
    path(
        "labs/<str:lab_name>/lab-attention/",
        view_cache(views.LabDetailsAttentionView),
        name="labDetailsLabAttention",
    ),
    path(
        "labs/<str:lab_name>/builds/",
        view_cache(views.LabDetailsBuildsView),
        name="labDetailsBuilds",
    ),
    path(
        "labs/<str:lab_name>/boots/",
        view_cache(views.LabDetailsBootsView),
        name="labDetailsBoots",
    ),
    path(
        "labs/<str:lab_name>/tests/",
        view_cache(views.LabDetailsTestsView),
        name="labDetailsTests",
    ),
    path(
        "labs/<str:lab_name>/",
        view_cache(views.LabDetailsView),
        name="labDetails",
    ),
    path(
        "labs/",
        view_cache(views.LabView),
        name="labs",
    ),
    path(
        "hardware-by-revision/",
        view_cache(views.HardwareByRevisionView),
        name="hardwareByRevision",
    ),
    path(
        "issue/",
        view_cache(views.IssueView, key_prefix=issue_cache_prefix),
        name="issue",
    ),
    path(
        "issue/extras/", view_cache(views.IssueExtraDetails), name="issueExtraDetails"
    ),
    path(
        "issue/<str:issue_id>",
        view_cache(views.IssueDetails, key_prefix=issue_cache_prefix),
        name="issueDetails",
    ),
    path(
        "issue/<str:issue_id>/tests",
        view_cache(
            views.IssueDetailsTests,
            key_prefix="facts" if settings.USE_FACT_ISSUE_TESTS else None,
        ),
        name="issueDetailsTests",
    ),
    path(
        "issue/<str:issue_id>/builds",
        view_cache(
            views.IssueDetailsBuilds,
            key_prefix="facts" if settings.USE_FACT_ISSUE_BUILDS else None,
        ),
        name="issueDetailsBuilds",
    ),
    # DRF Spectacular
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "schema/swagger-ui/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "schema/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"
    ),
    path("proxy/", views.ProxyView.as_view(), name="proxyView"),
    path("origins/", views.OriginsView.as_view(), name="originsView"),
    path("tree-report/", views.TreeReport.as_view(), name="treeReportView"),
    path("metrics/", views.MetricsView.as_view(), name="metricsView"),
    path(
        "analytics/visible/",
        views.VisibleTimeView.as_view(),
        name="visibleTime",
    ),
]
