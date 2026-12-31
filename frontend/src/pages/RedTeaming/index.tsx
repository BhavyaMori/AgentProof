import { ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function RedTeamingPage(): JSX.Element {
  return (
    <AppShell title="Red Teaming" breadcrumb="Security">
      <Card>
        <CardContent>
          <EmptyState
            icon={<ShieldAlert className="h-5 w-5" />}
            title="Red Teaming"
            description="Execute defensive adversarial suites for prompt injection, jailbreaks, and data leakage, and review redacted security findings here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default RedTeamingPage;
