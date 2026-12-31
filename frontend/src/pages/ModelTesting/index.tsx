import { FlaskConical } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function ModelTestingPage(): JSX.Element {
  return (
    <AppShell title="Model Testing" breadcrumb="Testing">
      <Card>
        <CardContent>
          <EmptyState
            icon={<FlaskConical className="h-5 w-5" />}
            title="Model Testing"
            description="Register LLM endpoints, launch prompt experiments, and inspect latency, tokens, and generated responses here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default ModelTestingPage;
