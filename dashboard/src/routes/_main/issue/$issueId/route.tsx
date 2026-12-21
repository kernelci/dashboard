import { z } from 'zod';

import { createFileRoute, stripSearchParams } from '@tanstack/react-router';

import {
  zTableFilterInfoDefault,
  zTableFilterInfoValidator,
} from '@/types/tree/TreeDetails';
import { DEFAULT_ORIGIN, type SearchSchema } from '@/types/general';
import { zLogId } from '@/types/commonDetails';

export const issueDetailsDefaultValues = {
  origin: DEFAULT_ORIGIN,
  tableFilter: zTableFilterInfoDefault,
  issueVersion: undefined,
};

export const issueDetailsSearchSchema = z.object({
  tableFilter: zTableFilterInfoValidator,
  issueVersion: z.number().optional(),
  logId: zLogId,
} satisfies SearchSchema);

export const Route = createFileRoute('/_main/issue/$issueId')({
  validateSearch: issueDetailsSearchSchema,
  search: { middlewares: [stripSearchParams(issueDetailsDefaultValues)] },
});
