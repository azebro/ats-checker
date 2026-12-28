import ResultsClientPage from "./ResultsClientPage";

interface ResultsPageProps {
  params: Promise<{
    jobId: string;
  }>;
}

export default async function ResultsPage({ params }: ResultsPageProps) {
  const { jobId } = await params;
  return <ResultsClientPage jobId={jobId} />;
}
