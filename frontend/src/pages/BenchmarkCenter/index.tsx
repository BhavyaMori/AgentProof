import { Gauge } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function BenchmarkCenterPage(): JSX.Element {
  return (
    <AppShell title="Benchmark Center" breadcrumb="Benchmarks">
      <Card>
        <CardContent>
          <EmptyState
            icon={<Gauge className="h-5 w-5" />}
            title="Benchmark Center"
            description="Run accuracy, relevance, completeness, instruction-following, hallucination detection, and LLM-as-a-Judge suites here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default BenchmarkCenterPage;
