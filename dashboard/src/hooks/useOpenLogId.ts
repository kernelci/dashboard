import { useCallback } from 'react';

import { useNavigate, useSearch } from '@tanstack/react-router';

export const logIdFromSearch = (value: unknown): string | undefined =>
  typeof value === 'string' && value !== '' ? value : undefined;

export const useOpenLogId = (): {
  currentLogId: string | undefined;
  setLog: (id: string | undefined) => void;
} => {
  const search = useSearch({ strict: false });
  const navigate = useNavigate();
  const currentLogId = logIdFromSearch(
    'logId' in search ? search.logId : undefined,
  );

  const setLog = useCallback(
    (id: string | undefined) => {
      void navigate({
        to: '.',
        search: prev => ({ ...prev, logId: id }),
        state: s => s,
        replace: true,
      });
    },
    [navigate],
  );

  return { currentLogId, setLog };
};
