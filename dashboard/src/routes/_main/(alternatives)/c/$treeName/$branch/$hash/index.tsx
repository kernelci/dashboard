import { createFileRoute, redirect } from '@tanstack/react-router';

import { treeDetailsDefaultValues } from '@/routes/_main/tree/$treeId/route';
import { DEFAULT_LISTING_INTERVAL_IN_DAYS } from '@/utils/constants/general';

export const Route = createFileRoute(
  '/_main/(alternatives)/c/$treeName/$branch/$hash/',
)({
  loaderDeps: ({ search }) => ({ search }),
  loader: ({ deps, params }) => {
    throw redirect({
      to: '/tree/$treeName/$branch/$hash',
      search: {
        intervalInDays: DEFAULT_LISTING_INTERVAL_IN_DAYS,
        treeSearch: '',
        ...treeDetailsDefaultValues,
        ...deps.search,
      },
      params,
    });
  },
});
