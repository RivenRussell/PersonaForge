import { CheckCircle, Power, Save } from "lucide-react";
import { useEffect, useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ApiError,
  activateProvider,
  getCurrentProvider,
  saveProvider,
  validateProvider,
  type ProviderInput,
  type ProviderType,
  type ProviderValidationResult,
  type ProviderView
} from "../api/client";

type ProviderPageApi = {
  validateProvider: (input: ProviderInput) => Promise<ProviderValidationResult>;
  saveProvider: (input: ProviderInput) => Promise<{ provider_id: string }>;
  activateProvider: (providerId: string) => Promise<void>;
  getCurrentProvider: () => Promise<ProviderView | null>;
};

const realApi: ProviderPageApi = {
  validateProvider,
  saveProvider,
  activateProvider,
  getCurrentProvider
};

type ProviderPageProps = {
  api?: ProviderPageApi;
};

export function ProviderPage({ api = realApi }: ProviderPageProps) {
  const [providerType, setProviderType] = useState<ProviderType>("local");
  const [baseUrl, setBaseUrl] = useState("http://localhost:11434/v1");
  const [apiKey, setApiKey] = useState("");
  const [chatModel, setChatModel] = useState("");
  const [embeddingProviderType, setEmbeddingProviderType] = useState<ProviderType>("local");
  const [embeddingBaseUrl, setEmbeddingBaseUrl] = useState("http://localhost:11434/v1");
  const [embeddingApiKey, setEmbeddingApiKey] = useState("");
  const [embeddingModel, setEmbeddingModel] = useState("");
  const [timeoutSeconds, setTimeoutSeconds] = useState("30");
  const [cloudPrivacyConfirmed, setCloudPrivacyConfirmed] = useState(false);
  const [currentProvider, setCurrentProvider] = useState<ProviderView | null>(null);
  const [savedProviderId, setSavedProviderId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getCurrentProvider()
      .then((provider) => {
        if (!cancelled) {
          setCurrentProvider(provider);
          setSavedProviderId(provider?.provider_id ?? null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatusMessage("No active provider configured.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [api]);

  async function handleValidate() {
    if (!canSendCloudRequest()) {
      return;
    }
    clearMessages();
    const validationMessage = validateRequiredFields();
    if (validationMessage) {
      setErrorMessage(validationMessage);
      return;
    }
    try {
      const result = await api.validateProvider(buildInput());
      setStatusMessage(result.message);
    } catch (error) {
      setErrorMessage(providerRequestErrorMessage(error, "Provider validation failed."));
    }
  }

  async function handleSave() {
    if (!canSendCloudRequest()) {
      return;
    }
    clearMessages();
    const validationMessage = validateRequiredFields();
    if (validationMessage) {
      setErrorMessage(validationMessage);
      return;
    }
    try {
      const result = await api.saveProvider(buildInput());
      setSavedProviderId(result.provider_id);
      setStatusMessage("Provider saved.");
    } catch (error) {
      setErrorMessage(providerRequestErrorMessage(error, "Provider save failed."));
    }
  }

  async function handleActivate() {
    const providerId = savedProviderId ?? currentProvider?.provider_id;
    if (!providerId) {
      setErrorMessage("Save a provider before activating it.");
      return;
    }
    clearMessages();
    try {
      await api.activateProvider(providerId);
      const provider = await api.getCurrentProvider();
      setCurrentProvider(provider);
      setStatusMessage("Provider activated.");
    } catch (error) {
      setErrorMessage(providerRequestErrorMessage(error, "Provider activation failed."));
    }
  }

  function buildInput(): ProviderInput {
    return {
      provider_type: providerType,
      base_url: baseUrl,
      api_key: apiKey || undefined,
      chat_model: chatModel,
      embedding_provider_type: embeddingProviderType,
      embedding_base_url: embeddingBaseUrl || undefined,
      embedding_api_key: embeddingApiKey || undefined,
      embedding_model: embeddingModel,
      timeout_seconds: Number(timeoutSeconds) || undefined,
      cloud_privacy_confirmed:
        providerType === "cloud" || embeddingProviderType === "cloud"
          ? cloudPrivacyConfirmed
          : undefined
    };
  }

  function canSendCloudRequest() {
    if ((providerType === "cloud" || embeddingProviderType === "cloud") && !cloudPrivacyConfirmed) {
      setStatusMessage(null);
      setErrorMessage(
        "Confirm that retrieved snippets, your message, and needed context may be sent to a third-party model service."
      );
      return false;
    }
    return true;
  }

  function validateRequiredFields() {
    if (providerType === "cloud" && !apiKey.trim()) {
      return "Chat cloud provider requires a Chat API key.";
    }
    if (embeddingProviderType === "cloud" && !embeddingApiKey.trim()) {
      return "Cloud embedding provider requires an Embedding API key.";
    }
    if (!chatModel.trim()) {
      return "Chat model is required.";
    }
    if (!embeddingModel.trim()) {
      return "Embedding model is required.";
    }
    return null;
  }

  function clearMessages() {
    setStatusMessage(null);
    setErrorMessage(null);
  }

  function handleChatProviderTypeChange(nextProviderType: ProviderType) {
    setProviderType(nextProviderType);
    if (nextProviderType === "cloud") {
      setBaseUrl("https://api.deepseek.com");
      setApiKey("");
      setChatModel("deepseek-v4-flash");
      setCloudPrivacyConfirmed(false);
    }
  }

  function handleEmbeddingProviderTypeChange(nextProviderType: ProviderType) {
    setEmbeddingProviderType(nextProviderType);
    if (nextProviderType === "cloud") {
      setEmbeddingBaseUrl("https://api.siliconflow.cn/v1");
      setEmbeddingApiKey("");
      setEmbeddingModel("BAAI/bge-m3");
      setCloudPrivacyConfirmed(false);
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Model Provider</h1>
        <p className="page-description">Configure OpenAI-compatible chat and embedding providers for local or cloud use.</p>
      </div>

      <form className="form-grid">
        <div className="two-column-grid">
          <Card aria-labelledby="chat-provider-heading">
            <CardHeader>
              <CardTitle id="chat-provider-heading">Chat Provider</CardTitle>
            </CardHeader>
            <CardContent className="form-grid">
              <ProviderTypeControl
                label="Chat provider type"
                localLabel="Chat Local"
                cloudLabel="Chat Cloud"
                value={providerType}
                onChange={handleChatProviderTypeChange}
              />
              <Label>
                <span>Chat Base URL</span>
                <Input value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} />
              </Label>
              <Label>
                <span>Chat API key</span>
                <Input
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                  type="password"
                  autoComplete="off"
                />
              </Label>
              <Label>
                <span>Chat model</span>
                <Input value={chatModel} onChange={(event) => setChatModel(event.target.value)} />
              </Label>
            </CardContent>
          </Card>

          <Card aria-labelledby="embedding-provider-heading">
            <CardHeader>
              <CardTitle id="embedding-provider-heading">Embedding Provider</CardTitle>
            </CardHeader>
            <CardContent className="form-grid">
              <ProviderTypeControl
                label="Embedding provider type"
                localLabel="Embedding Local"
                cloudLabel="Embedding Cloud"
                value={embeddingProviderType}
                onChange={handleEmbeddingProviderTypeChange}
              />
              <Label>
                <span>Embedding Base URL</span>
                <Input
                  value={embeddingBaseUrl}
                  onChange={(event) => setEmbeddingBaseUrl(event.target.value)}
                />
              </Label>
              <Label>
                <span>Embedding API key</span>
                <Input
                  value={embeddingApiKey}
                  onChange={(event) => setEmbeddingApiKey(event.target.value)}
                  type="password"
                  autoComplete="off"
                />
              </Label>
              <Label>
                <span>Embedding model</span>
                <Input value={embeddingModel} onChange={(event) => setEmbeddingModel(event.target.value)} />
              </Label>
            </CardContent>
          </Card>
        </div>

        <Label>
          <span>Timeout seconds</span>
          <Input
            value={timeoutSeconds}
            onChange={(event) => setTimeoutSeconds(event.target.value)}
            inputMode="numeric"
          />
        </Label>

        {providerType === "cloud" || embeddingProviderType === "cloud" ? (
          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={cloudPrivacyConfirmed}
              onChange={(event) => setCloudPrivacyConfirmed(event.target.checked)}
            />
            Cloud provider privacy confirmed.
          </label>
        ) : null}
      </form>

      <div className="button-row">
        <Button type="button" variant="outline" onClick={handleValidate}>
          <CheckCircle size={16} aria-hidden="true" />
          Validate
        </Button>
        <Button type="button" onClick={handleSave}>
          <Save size={16} aria-hidden="true" />
          Save
        </Button>
        <Button type="button" variant="secondary" onClick={handleActivate}>
          <Power size={16} aria-hidden="true" />
          Activate
        </Button>
      </div>

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}

      {currentProvider ? (
        <Card aria-label="Current provider">
          <CardHeader>
            <CardTitle>Current Provider</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="summary-list">
              <div>
                <dt>Type</dt>
                <dd>{currentProvider.provider_type}</dd>
              </div>
              <div>
                <dt>Base URL</dt>
                <dd>{currentProvider.base_url}</dd>
              </div>
              <div>
                <dt>Chat model</dt>
                <dd>{currentProvider.chat_model}</dd>
              </div>
              <div>
                <dt>Embedding model</dt>
                <dd>{currentProvider.embedding_model}</dd>
              </div>
              <div>
                <dt>Embedding type</dt>
                <dd>{currentProvider.embedding_provider_type ?? "local"}</dd>
              </div>
              <div>
                <dt>Embedding URL</dt>
                <dd>{currentProvider.embedding_base_url ?? "Not set"}</dd>
              </div>
              <div>
                <dt>API key</dt>
                <dd>{currentProvider.api_key ?? "Not set"}</dd>
              </div>
              <div>
                <dt>Embedding key</dt>
                <dd>{currentProvider.embedding_api_key ?? "Not set"}</dd>
              </div>
            </dl>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function providerRequestErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof TypeError) {
    return "Could not reach the backend. Check that the backend is running and that the page URL is a local PersonaForge address.";
  }
  return fallback;
}

function ProviderTypeControl({
  label,
  localLabel,
  cloudLabel,
  value,
  onChange
}: {
  label: string;
  localLabel: string;
  cloudLabel: string;
  value: ProviderType;
  onChange: (value: ProviderType) => void;
}) {
  return (
    <Tabs aria-label={label}>
      <TabsList>
        <TabsTrigger
        type="button"
        active={value === "local"}
        onClick={() => onChange("local")}
      >
        {localLabel}
        </TabsTrigger>
        <TabsTrigger
        type="button"
        active={value === "cloud"}
        onClick={() => onChange("cloud")}
      >
        {cloudLabel}
        </TabsTrigger>
      </TabsList>
    </Tabs>
  );
}
