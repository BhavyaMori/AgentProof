import { LayoutDashboard } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function EvaluationCenterPage(): JSX.Element {
  return (
    <AppShell
      title="AI Evaluation Center"
      breadcrumb="Overview"
      statusBadge={{ label: "Foundation Ready", variant: "success" }}
    >
      <Card>
        <CardContent>
          <EmptyState
            icon={<LayoutDashboard className="h-5 w-5" />}
            title="AI Evaluation Center"
            description="Unified overview of model reliability scores, recent experiment runs, hallucination rates, and red-team safety status will appear here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default EvaluationCenterPage;
