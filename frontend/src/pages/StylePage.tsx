import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getStyleProfile, rebuildStyle, type StyleProfile } from "../api/client";

type StylePageApi = {
  rebuildStyle: () => Promise<StyleProfile>;
  getStyleProfile: () => Promise<StyleProfile | null>;
};

const realApi: StylePageApi = {
  rebuildStyle,
  getStyleProfile
};

type StylePageProps = {
  api?: StylePageApi;
};

export function StylePage({ api = realApi }: StylePageProps) {
  const [profile, setProfile] = useState<StyleProfile | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getStyleProfile()
      .then((nextProfile) => {
        if (!cancelled) {
          setProfile(nextProfile ? normalizeProfile(nextProfile) : null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatusMessage("No style profile has been built yet.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [api]);

  async function handleRebuild() {
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const result = await api.rebuildStyle();
      setProfile(normalizeProfile(result));
      setStatusMessage("Style profile rebuilt.");
    } catch {
      setProfile({
        status: "insufficient_data",
        message_count: 0,
        average_length: 0,
        short_reply_ratio: 0,
        punctuation: {},
        common_endings: [],
        common_expressions: [],
        top_repeated_phrases: [],
        refusal_examples: [],
        examples: []
      });
      setErrorMessage("Not enough target messages to build a strong style profile.");
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Style</h1>
        <p className="page-description">
          Build a lightweight statistical style profile from authorized target messages. It captures wording habits and sample replies; it is not a trained personality model.
        </p>
      </div>

      <div className="button-row">
        <Button type="button" onClick={handleRebuild}>
          <RefreshCw size={16} aria-hidden="true" />
          Rebuild Style
        </Button>
      </div>

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}

      {profile ? (
        <StyleProfileView profile={profile} />
      ) : (
        <Card>
          <CardContent>
            <p className="muted">No style profile yet.</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function StyleProfileView({ profile }: { profile: StyleProfile }) {
  if (profile.status === "insufficient_data") {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Insufficient Data</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="muted">Add more authorized target messages before relying on style claims.</p>
        </CardContent>
      </Card>
    );
  }

  return (
    <section className="section-grid">
      <Card>
        <CardHeader>
          <CardTitle>Style Profile</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="summary-list">
            <div>
              <dt>Status</dt>
              <dd>{profile.status}</dd>
            </div>
            <div>
              <dt>What This Captures</dt>
              <dd>reply length, short replies, punctuation, endings, common expressions, refusals, and examples</dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      <div className="kpi-grid">
        <KpiCard label="Target messages" value={String(profile.message_count)} />
        <KpiCard label="Reply length" value={formatDecimal(profile.average_length)} />
        <KpiCard label="Short replies" value={`${Math.round(profile.short_reply_ratio * 100)}%`} />
      </div>

      <div className="two-column-grid">
        <TokenCard title="Common Expressions" values={commonExpressions(profile)} emptyText="No strong expression signals yet." />
        <TokenCard title="Common Endings" values={profile.common_endings} emptyText="No repeated endings yet." />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Punctuation</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="citation-list">
            {Object.entries(profile.punctuation).map(([mark, count]) => (
              <li key={mark}>
                {mark}: {count}
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Refusal Examples</CardTitle>
        </CardHeader>
        <CardContent>
          {profile.refusal_examples.length === 0 ? <p className="muted">No refusal examples.</p> : null}
          <ul className="citation-list">
            {profile.refusal_examples.map((example) => (
              <li key={example}>{example}</li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Style Examples</CardTitle>
        </CardHeader>
        <CardContent>
          {profile.examples.length === 0 ? <p className="muted">No style examples.</p> : null}
          <ul className="citation-list">
            {profile.examples.map((example) => (
              <li key={example.id}>{example.content}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </section>
  );
}

function TokenCard({ title, values, emptyText }: { title: string; values: string[]; emptyText: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {values.length === 0 ? <p className="muted">{emptyText}</p> : null}
        <div className="token-list">
          {values.map((value) => (
            <Badge key={value} variant="secondary">
              {value}
            </Badge>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function KpiCard({ label, value }: { label: string; value: string }) {
  return (
    <Card>
      <CardContent>
        <div className="kpi-value">{value}</div>
        <p className="kpi-label">{label}</p>
      </CardContent>
    </Card>
  );
}

function formatDecimal(value: number): string {
  return Number.isFinite(value) ? value.toFixed(1) : "0.0";
}

function commonExpressions(profile: StyleProfile): string[] {
  const values = [...profile.common_expressions, ...profile.top_repeated_phrases];
  return values.filter((value, index) => values.indexOf(value) === index);
}

function normalizeProfile(profile: StyleProfile): StyleProfile {
  return {
    ...profile,
    examples: profile.examples ?? [],
    common_endings: profile.common_endings ?? [],
    common_expressions: profile.common_expressions ?? [],
    top_repeated_phrases: profile.top_repeated_phrases ?? [],
    refusal_examples: profile.refusal_examples ?? [],
    punctuation: Object.fromEntries(
      Object.entries(profile.punctuation ?? {}).filter(([, count]) => count > 0)
    )
  };
}
