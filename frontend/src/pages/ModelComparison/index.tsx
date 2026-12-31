import { GitCompareArrows } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function ModelComparisonPage(): JSX.Element {
  return (
    <AppShell title="Model Comparison" breadcrumb="Statistics">
      <Card>
        <CardContent>
          <EmptyState
            icon={<GitCompareArrows className="h-5 w-5" />}
            title="Model Comparison"
            description="Compare baseline vs. candidate models with paired/unpaired significance tests, confidence intervals, effect sizes, leaderboards, and score distributions here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default ModelComparisonPage;
