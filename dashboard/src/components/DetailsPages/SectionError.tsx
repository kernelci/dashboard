import { HttpStatusCode } from 'axios';
import { Fragment, memo, useMemo, type JSX } from 'react';
import { RiProhibited2Line } from 'react-icons/ri';
import type { MessageDescriptor } from 'react-intl';
import { FormattedMessage } from 'react-intl';

export type TErrorVariant = 'warning' | 'error';
interface ISectionError {
  errorMessage?: string;
  isLoading?: boolean;
  isEmpty?: boolean;
  emptyLabel?: MessageDescriptor['id'];
  customEmptyDataComponent?: JSX.Element;
  variant?: TErrorVariant;
  forceErrorMessageUse?: boolean;
}

type IErrorMessage = {
  label: string;
  id: MessageDescriptor['id'];
};

const globalErrorMessage: Record<TErrorVariant, IErrorMessage> = {
  warning: {
    label: 'Warning',
    id: 'global.warning',
  },
  error: {
    label: 'Error',
    id: 'global.error',
  },
};

const SectionError = ({
  errorMessage,
  isLoading,
  isEmpty,
  emptyLabel = 'global.noResults',
  customEmptyDataComponent,
  variant = 'error',
  forceErrorMessageUse = false,
}: ISectionError): JSX.Element => {
  let errorStatusCode: number | undefined;
  let errorResponseMessage: string | undefined;
  const splittedError = errorMessage?.split(':');
  if (splittedError && splittedError.length > 1) {
    errorStatusCode = parseInt(splittedError[0]);
    errorResponseMessage = splittedError[1];
  }

  const isMissingStatus =
    errorStatusCode === HttpStatusCode.Ok ||
    errorStatusCode === HttpStatusCode.NotFound;

  const message = useMemo((): MessageDescriptor['id'] => {
    if (isLoading) {
      return 'global.loading';
    } else if (isEmpty || isMissingStatus) {
      return emptyLabel;
    } else if (errorMessage) {
      return globalErrorMessage[variant].id;
    }
    return globalErrorMessage[variant].id;
  }, [emptyLabel, errorMessage, isEmpty, isLoading, isMissingStatus, variant]);

  if (isLoading === undefined) {
    return customEmptyDataComponent ?? <Fragment />;
  }

  return (
    <div className="text-weak-gray flex flex-col items-center py-6">
      {variant === 'error' && !isLoading && !isMissingStatus && (
        <RiProhibited2Line className="h-14 w-14" />
      )}
      <p className="px-4 text-center text-2xl font-semibold">
        <FormattedMessage id={message} />
      </p>
      {((errorMessage && !isMissingStatus) || forceErrorMessageUse) && (
        <p>
          {globalErrorMessage[variant].label}:{' '}
          {errorResponseMessage ?? errorMessage}
        </p>
      )}
    </div>
  );
};
export const MemoizedSectionError = memo(SectionError);
