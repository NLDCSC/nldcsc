from contextlib import contextmanager
from functools import partial, wraps
from typing import (
    Callable,
    Iterator,
    Literal,
    ParamSpec,
    Protocol,
    Type,
    TypeAlias,
    TypeVar,
    Union,
)

from nldcsc.http_apis.base_class.cached_base_class import CachedAPI
from .objects import (
    NexposeAssetVulnerabilities,
    NexposeAssets,
    NexposeLink,
    NexposePage,
    NexposeResource,
    NexposeSortingDirection,
    NexposeSearchMatch,
    NexposeFilter,
    NexposeVulnerability,
    NexposeSolution,
    NexposeVulnerabilities,
    NexposeSolutions,
    NexposeVulnerabilitySolutions,
    NexposeReport,
    NexposeReports,
    NexposeReportInstance,
    NexposeReportInstances,
    NexposeSites,
)

T = TypeVar("T")
P = ParamSpec("P")


def as_object(obj: Type[T], transform: Callable[..., T] = None):
    """
    Wrapper to transform a dict into a object.

    Args:
        obj (Type[T]): Object to to transform to.
        transform (Callable[..., T], optional): Method that transforms the dict into the object. Defaults to None.

    Returns:
        Callable[..., Callable[..., T]]: Wrapper that transforms the dict into the object.
    """

    def wrapper(f: Callable[P, dict]) -> Callable[P, T]:
        @wraps(f)
        def inner(*args, **kwargs) -> T:
            r = f(*args, **kwargs)

            try:
                if transform:
                    return transform(r)
                return obj(**r)
            except Exception as e:
                raise ValueError(
                    f"Failed transforming response for {f.__name__} into {obj=} -> {e=}"
                )

        return inner

    return wrapper


NO_STORE = {"Cache-Control": "no-store"}

ReportInstanceId: TypeAlias = Union[int, Literal["latest"]]

Sorting: TypeAlias = list[
    tuple[str, Union[Literal["ASC"], Literal["DESC"], NexposeSortingDirection]]
]


class NexposePageResponse(Protocol[T]):
    links: list[NexposeLink]
    page: NexposePage
    resources: list[T]


class NexposePageSource(Protocol[T]):
    def __call__(self, page: int) -> NexposePageResponse[T]: ...


class NexposeClient(CachedAPI):
    def _pss_to_params(self, page: int = 0, size: int = 10, sorting: Sorting = None):
        """
        Transforms page, size and sorting (pss) to a params dict.

        Args:
            page (int, optional): page to start 0 indexed. Defaults to 0.
            size (int, optional): size per page. Defaults to 10.
            sorting (Sorting, optional): how to sort the page. Defaults to None.

        Returns:
            dict: params formatted as dict
        """

        params = {
            "page": page,
            "size": size,
        }

        if sorting:
            params["sort"] = [f"{field},{order}" for field, order in sorting]

        return params

    def _iter_pages(
        self,
        source: NexposePageSource[T],
        offset: int = 0,
        batch_size: int = 100,
    ):
        """
        Reusable generator to iter through paginated nexpose responses.

        Args:
            source (NexposePageSource[T]): Function to call and get a paginated response; function should accept kwarg 'page'
            offset (int, optional): Amount of resources to initially skip. Defaults to 0.
            batch_size (int, optional): Amount of resources to retrieve per page. Defaults to 100.

        Yields:
            T: Type that is returned from the source function as resource
        """
        page = offset // batch_size
        skip = offset % batch_size

        while True:
            assets = source(page=page)

            page += 1

            if skip:
                assets.resources = assets.resources[skip:]
                skip = 0

            yield from assets.resources

            if assets.page is None or page >= assets.page.total_pages:
                break

    @as_object(NexposeAssets, NexposeAssets.from_dict)
    def get_assets(
        self,
        page: int = 0,
        size: int = 10,
        sorting: Sorting = None,
        filters: list[NexposeFilter] = None,
        match: Union[
            Literal["any"], Literal["all"], NexposeSearchMatch
        ] = NexposeSearchMatch.ALL,
    ):
        """
        gets an page of assets.

        Args:
            page (int, optional): page number to retrieve. Defaults to 0.
            size (int, optional): amount of resources on the page. Defaults to 10.
            sorting (Sorting, optional): how to sort the assets. Defaults to None.
            filters (list[NexposeFilter], optional): filters to apply to search for specific assets. Defaults to None.
            match ( NexposeSearchMatch, optional): match method to use when searching. Defaults to NexposeSearchMatch.ALL.

        Returns:
            NexposeAssets: paginated response
        """
        params = self._pss_to_params(page, size, sorting)

        if filters:
            resource = "assets/search"

            return self.call(
                self.methods.POST,
                resource,
                params=params,
                json={"filters": filters, "match": match},
            )

        else:
            resource = "assets"

            return self.call(self.methods.GET, resource, params=params)

    def iter_assets(
        self,
        offset: int = 0,
        batch_size: int = 100,
        sorting: Sorting = None,
        filters: list[NexposeFilter] = None,
        match: Union[
            Literal["any"], Literal["all"], NexposeSearchMatch
        ] = NexposeSearchMatch.ALL,
    ):
        """
        iter asset from pages starting at an offset.

        Args:
            offset (int, optional): offset to start iterating from. Defaults to 0.
            batch_size (int, optional): amount of assets to retrieve per page. Defaults to 100.
            sorting (Sorting, optional): how the assets are sorted. Defaults to None.
            filters (list[NexposeFilter], optional): filters to apply to the assets. Defaults to None.
            match ( NexposeSearchMatch, optional): match method to use when searching. Defaults to NexposeSearchMatch.ALL..

        Yields:
            NexposeResource: Singular asset
        """
        yield from self._iter_pages(
            partial(
                self.get_assets,
                size=batch_size,
                sorting=sorting,
                filters=filters,
                match=match,
            ),
            offset,
            batch_size,
        )

    @as_object(NexposeVulnerabilities, NexposeVulnerabilities.from_dict)
    def get_vulnerabilities(
        self, page: int = 0, size: int = 10, sorting: Sorting = None
    ):
        """Get a page of vulnerabilities."""
        return self.call(
            self.methods.GET,
            "vulnerabilities",
            params=self._pss_to_params(page, size, sorting),
        )

    def iter_vulnerabilities(
        self, offset: int = 0, batch_size: int = 100, sorting: Sorting = None
    ):
        """Iterate over vulnerabilities starting at ``offset``."""
        yield from self._iter_pages(
            partial(self.get_vulnerabilities, size=batch_size, sorting=sorting),
            offset,
            batch_size,
        )

    @as_object(NexposeSolutions, NexposeSolutions.from_dict)
    def get_solutions(self, page: int = 0, size: int = 10, sorting: Sorting = None):
        """Get a page of remediation solutions."""
        return self.call(
            self.methods.GET,
            "solutions",
            params=self._pss_to_params(page, size, sorting),
        )

    def iter_solutions(
        self, offset: int = 0, batch_size: int = 100, sorting: Sorting = None
    ):
        """Iterate over solutions starting at ``offset``."""
        yield from self._iter_pages(
            partial(self.get_solutions, size=batch_size, sorting=sorting),
            offset,
            batch_size,
        )

    def iter_asset_vulnerabilities(
        self,
        asset_id: int,
        offset: int = 0,
        batch_size: int = 100,
        sorting: Sorting = None,
    ):
        yield from self._iter_pages(
            partial(
                self.get_asset_vulnerabilities,
                asset_id=asset_id,
                size=batch_size,
                sorting=sorting,
            ),
            offset,
            batch_size,
        )
        """
        iter asset vulnerabilities starting at an offset.

        Args:
            asset_id (int): asset id to retrieve vulnerabilities from.
            offset (int, optional): offset to start iterating from. Defaults to 0.
            batch_size (int, optional): amount of assets to retrieve per page. Defaults to 100.
            sorting (Sorting, optional): how the assets are sorted. Defaults to None.

        Yields:
            NexposeVulnerability: Singular vulnerability on the requested asset
        """

    @as_object(NexposeAssetVulnerabilities, NexposeAssetVulnerabilities.from_dict)
    def get_asset_vulnerabilities(
        self, asset_id: int, page: int = 0, size: int = 10, sorting: Sorting = None
    ):
        """
        Get asset vulnerabilities.

        Args:
            asset_id (int): asset id to retrieve vulnerabilities from.
            page (int, optional): page to retrieve. Defaults to 0.
            size (int, optional): page size. Defaults to 10.
            sorting (Sorting, optional): how to sort the assets. Defaults to None.

        Returns:
            NexposeAssetVulnerabilities: paginated response
        """
        resource = f"assets/{asset_id}/vulnerabilities"

        return self.call(
            self.methods.GET, resource, params=self._pss_to_params(page, size, sorting)
        )

    @as_object(NexposeResource, NexposeResource.from_dict)
    def get_asset(self, asset_id: int):
        """
        Get a singular asset by id.

        Args:
            asset_id (int): asset id of asset to retrieve.

        Returns:
            NexposeResource: singular asset
        """
        resource = f"assets/{asset_id}"

        return self.call(self.methods.GET, resource)

    @as_object(NexposeVulnerability, NexposeVulnerability.from_dict)
    def get_vulnerability(self, vulnerability_id: str):
        """
        Gets a vulnerability by id

        Args:
            vulnerability_id (str): id of the vulnerability

        Returns:
            NexposeVulnerability: singular vulnerability
        """

        resource = f"vulnerabilities/{vulnerability_id}"

        return self.call(self.methods.GET, resource)

    @as_object(NexposeVulnerabilitySolutions, NexposeVulnerabilitySolutions.from_dict)
    def get_vulnerability_solutions(self, vulnerability_id: str):
        """
        Gets the solutions that can remediate a vulnerability.

        Args:
            vulnerability_id (str): id of the vulnerability

        Returns:
            NexposeVulnerabilitySolutions: collection of solution ids
        """

        resource = f"vulnerabilities/{vulnerability_id}/solutions"

        return self.call(self.methods.GET, resource)

    @as_object(NexposeSolution, NexposeSolution.from_dict)
    def get_solution(self, solution_id: str):
        """
        Gets a solution by id.

        Args:
            solution_id (str): id of the solution

        Returns:
            NexposeSolution: singular solution
        """

        resource = f"solutions/{solution_id}"

        return self.call(self.methods.GET, resource)

    @as_object(NexposeSites, NexposeSites.from_dict)
    def get_sites(self, page: int = 0, size: int = 10, sorting: Sorting = None):
        """
        Get a page of sites.

        Args:
            page (int, optional): page to retrieve. Defaults to 0.
            size (int, optional): page size. Defaults to 10.
            sorting (Sorting, optional): how to sort the sites. Defaults to None.

        Returns:
            NexposeSites: paginated response
        """
        return self.call(
            self.methods.GET,
            "sites",
            params=self._pss_to_params(page, size, sorting),
        )

    def iter_sites(
        self, offset: int = 0, batch_size: int = 100, sorting: Sorting = None
    ):
        """
        Iterate over sites starting at an offset.

        Yields:
            NexposeSite: singular site
        """
        yield from self._iter_pages(
            partial(self.get_sites, size=batch_size, sorting=sorting),
            offset,
            batch_size,
        )

    @as_object(NexposeReports, NexposeReports.from_dict)
    def get_reports(self, page: int = 0, size: int = 10, sorting: Sorting = None):
        """
        Get a page of report configurations. Not cached.

        Args:
            page (int, optional): page to retrieve. Defaults to 0.
            size (int, optional): page size. Defaults to 10.
            sorting (Sorting, optional): how to sort the reports. Defaults to None.

        Returns:
            NexposeReports: paginated response
        """
        return self.call(
            self.methods.GET,
            "reports",
            params=self._pss_to_params(page, size, sorting),
            headers=NO_STORE,
        )

    def iter_reports(
        self, offset: int = 0, batch_size: int = 100, sorting: Sorting = None
    ):
        """
        Iterate over report configurations starting at an offset. Not cached.

        Yields:
            NexposeReport: singular report configuration
        """
        yield from self._iter_pages(
            partial(self.get_reports, size=batch_size, sorting=sorting),
            offset,
            batch_size,
        )

    @as_object(NexposeReport, NexposeReport.from_dict)
    def get_report(self, report_id: int):
        """
        Get a report configuration by id. Not cached.

        Args:
            report_id (int): id of the report

        Returns:
            NexposeReport: report configuration
        """
        return self.call(self.methods.GET, f"reports/{report_id}", headers=NO_STORE)

    def create_report(self, report: dict) -> int:
        """
        Create a report configuration.

        Args:
            report (dict): report body as accepted by the Nexpose API, e.g.
                {"name": ..., "format": "sql-query", "query": ..., "version": "2.3.0", "scope": {"sites": [1]}}

        Returns:
            int: id of the created report
        """
        return self.call(self.methods.POST, "reports", json=report)["id"]

    def update_report(self, report_id: int, report: dict) -> None:
        """
        Replace a report configuration.

        Args:
            report_id (int): id of the report
            report (dict): full report body, see create_report
        """
        self.call(self.methods.PUT, f"reports/{report_id}", json=report)

    def delete_report(self, report_id: int) -> None:
        """
        Delete a report configuration and its stored runs.

        Args:
            report_id (int): id of the report
        """
        self.call(self.methods.DELETE, f"reports/{report_id}")

    def generate_report(self, report_id: int) -> int:
        """
        Start a run of a report.

        Args:
            report_id (int): id of the report

        Returns:
            int: id of the started report instance (run)
        """
        return self.call(self.methods.POST, f"reports/{report_id}/generate")["id"]

    @as_object(NexposeReportInstance, NexposeReportInstance.from_dict)
    def get_report_instance(
        self, report_id: int, instance_id: ReportInstanceId = "latest"
    ):
        """
        Get the status of one run of a report. Not cached, so it can be polled.

        Args:
            report_id (int): id of the report
            instance_id (int | "latest", optional): id of the run. Defaults to "latest".

        Returns:
            NexposeReportInstance: the run, see NexposeReportStatus for its status values
        """
        return self.call(
            self.methods.GET,
            f"reports/{report_id}/history/{instance_id}",
            headers=NO_STORE,
        )

    @as_object(NexposeReportInstances, NexposeReportInstances.from_dict)
    def get_report_instances(self, report_id: int):
        """
        Get all stored runs of a report (not paginated by Nexpose). Not cached.

        Args:
            report_id (int): id of the report

        Returns:
            NexposeReportInstances: collection of runs
        """
        return self.call(
            self.methods.GET, f"reports/{report_id}/history", headers=NO_STORE
        )

    def delete_report_instance(self, report_id: int, instance_id: int) -> None:
        """
        Delete one stored run of a report, including its output.

        Args:
            report_id (int): id of the report
            instance_id (int): id of the run
        """
        self.call(self.methods.DELETE, f"reports/{report_id}/history/{instance_id}")

    @contextmanager
    def download_report(
        self,
        report_id: int,
        instance_id: ReportInstanceId = "latest",
        chunk_size: int = 1024 * 1024,
    ) -> Iterator[Iterator[bytes]]:
        """
        Stream the output of a report run. Not cached and never loaded into memory as a whole.

        Nexpose may send the output gzipped; the bytes are passed on as received. Requires the
        session to be persisted (the default), because a closed session ends the stream.

        Args:
            report_id (int): id of the report
            instance_id (int | "latest", optional): id of the run. Defaults to "latest".
            chunk_size (int, optional): bytes per chunk. Defaults to 1 MiB.

        Yields:
            Iterator[bytes]: chunks of the output

        Example:
            with client.download_report(12, 34) as chunks:
                for chunk in chunks:
                    f.write(chunk)
        """
        response = self.call(
            self.methods.GET,
            f"reports/{report_id}/history/{instance_id}/output",
            unpack_response=False,
            stream=True,
            headers=NO_STORE,
        )
        try:
            response.raise_for_status()
            yield response.iter_content(chunk_size=chunk_size)
        finally:
            response.close()

    def __repr__(self):
        return f"<{self.__class__.__name__}({self.build_url(None)})>"
