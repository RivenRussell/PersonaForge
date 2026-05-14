import { Trash2 } from "lucide-react";
import { useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { deletePersona, type DeletionResult } from "../api/client";

type DeletePageApi = {
  deletePersona: () => Promise<DeletionResult>;
};

const realApi: DeletePageApi = {
  deletePersona
};

type DeletePageProps = {
  api?: DeletePageApi;
};

const deletedScopes = [
  "imports",
  "messages",
  "sources",
  "Wiki entries",
  "style profile",
  "vector index",
  "chat sessions",
  "authorization records"
];

export function DeletePage({ api = realApi }: DeletePageProps) {
  const [confirmation, setConfirmation] = useState("");
  const [result, setResult] = useState<DeletionResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleDelete() {
    if (confirmation !== "DELETE") {
      return;
    }
    setErrorMessage(null);
    try {
      const nextResult = await api.deletePersona();
      setResult(nextResult);
      setConfirmation("");
    } catch {
      setErrorMessage("Persona data could not be deleted.");
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Delete</h1>
        <p className="page-description">Remove local persona data across imports, knowledge, style, retrieval, chats, and authorization records.</p>
      </div>

      <section className="danger-zone">
        <Card>
          <CardHeader>
            <CardTitle>Delete Persona Data</CardTitle>
          </CardHeader>
          <CardContent>
            <Accordion>
              <AccordionItem value="deleted-scopes">
                <AccordionTrigger>View data that will be deleted</AccordionTrigger>
                <AccordionContent>
                  <ul className="citation-list">
                    {deletedScopes.map((scope) => (
                      <li key={scope}>{scope}</li>
                    ))}
                  </ul>
                </AccordionContent>
              </AccordionItem>
            </Accordion>
          </CardContent>
        </Card>

        <div className="form-grid">
          <Label>
            <span>Confirmation</span>
            <Input
              value={confirmation}
              placeholder="DELETE"
              onChange={(event) => setConfirmation(event.target.value)}
            />
            <span className="muted">Type DELETE to enable deletion.</span>
          </Label>

          <Button
            type="button"
            variant="destructive"
            className="w-full"
            disabled={confirmation !== "DELETE"}
            onClick={handleDelete}
          >
            <Trash2 size={16} aria-hidden="true" />
            Delete Persona Data
          </Button>
        </div>
      </section>

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}

      {result ? (
        <Card>
          <CardHeader>
            <CardTitle>Deleted Counts</CardTitle>
          </CardHeader>
          <CardContent>
            {Object.keys(result.counts).length === 0 ? <p className="muted">No records reported.</p> : null}
            <dl className="summary-list">
              {Object.entries(result.counts).map(([name, count]) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd>{count}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
