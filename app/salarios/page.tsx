import { Suspense } from 'react';
import { AppNext } from '../AppNext';

export default function Page() {
  return (
    <Suspense>
      <AppNext aba="salarios" />
    </Suspense>
  );
}
