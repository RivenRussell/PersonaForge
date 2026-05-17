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

type SettingsPageApi = {
  validateProvider: (input: ProviderInput) => Promise<ProviderValidationResult>;
  saveProvider: (input: ProviderInput) => Promise<{ provider_id: string }>;
  activateProvider: (providerId: string) => Promise<void>;
  getCurrentProvider: () => Promise<ProviderView | null>;
};

const realApi: SettingsPageApi = {
  validateProvider,
  saveProvider,
  activateProvider,
  getCurrentProvider
};

type SettingsPageProps = {
  api?: SettingsPageApi;
};

export function SettingsPage({ api = realApi }: SettingsPageProps) {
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
    api.getCurrentProvider().then((provider) => {
      if (!cancelled) {
        setCurrentProvider(provider);
        setSavedProviderId(provider?.provider_id ?? null);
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
      setErrorMessage(providerRequestErrorMessage(error, "连接测试失败。"));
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
      setStatusMessage("配置已保存。");
    } catch (error) {
      setErrorMessage(providerRequestErrorMessage(error, "保存配置失败。"));
    }
  }

  async function handleActivate() {
    const providerId = savedProviderId ?? currentProvider?.provider_id;
    if (!providerId) {
      setErrorMessage("请先保存配置。");
      return;
    }
    clearMessages();
    try {
      await api.activateProvider(providerId);
      setCurrentProvider(await api.getCurrentProvider());
      setStatusMessage("配置已启用。");
    } catch (error) {
      setErrorMessage(providerRequestErrorMessage(error, "启用配置失败。"));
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
      setErrorMessage("请先确认云端隐私影响。");
      return false;
    }
    return true;
  }

  function validateRequiredFields() {
    if (providerType === "cloud" && !apiKey.trim()) {
      return "云端聊天服务需要 API 密钥。";
    }
    if (embeddingProviderType === "cloud" && !embeddingApiKey.trim()) {
      return "云端嵌入服务需要 API 密钥。";
    }
    if (!chatModel.trim()) {
      return "聊天模型不能为空。";
    }
    if (!embeddingModel.trim()) {
      return "嵌入模型不能为空。";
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
        <h1 className="page-title">设置</h1>
        <p className="page-description">管理模型服务、连接配置和隐私确认。</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>模型服务</CardTitle>
        </CardHeader>
        <CardContent className="form-grid">
          <div className="two-column-grid">
            <ProviderSettingsCard
              title="聊天服务"
              value={providerType}
              onChange={handleChatProviderTypeChange}
              baseUrl={baseUrl}
              onBaseUrlChange={setBaseUrl}
              apiKey={apiKey}
              onApiKeyChange={setApiKey}
              model={chatModel}
              onModelChange={setChatModel}
              modelLabel="聊天模型"
            />
            <ProviderSettingsCard
              title="嵌入服务"
              value={embeddingProviderType}
              onChange={handleEmbeddingProviderTypeChange}
              baseUrl={embeddingBaseUrl}
              onBaseUrlChange={setEmbeddingBaseUrl}
              apiKey={embeddingApiKey}
              onApiKeyChange={setEmbeddingApiKey}
              model={embeddingModel}
              onModelChange={setEmbeddingModel}
              modelLabel="嵌入模型"
            />
          </div>

          <Label>
            <span>超时时间</span>
            <Input value={timeoutSeconds} onChange={(event) => setTimeoutSeconds(event.target.value)} />
          </Label>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={cloudPrivacyConfirmed}
              onChange={(event) => setCloudPrivacyConfirmed(event.target.checked)}
            />
            <span>云端隐私确认</span>
          </label>
        </CardContent>
      </Card>

      <div className="button-row">
        <Button type="button" variant="outline" onClick={handleValidate}>
          <CheckCircle size={16} aria-hidden="true" />
          连接测试
        </Button>
        <Button type="button" onClick={handleSave}>
          <Save size={16} aria-hidden="true" />
          保存配置
        </Button>
        <Button type="button" variant="secondary" onClick={handleActivate}>
          <Power size={16} aria-hidden="true" />
          启用配置
        </Button>
      </div>

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}
    </div>
  );
}

function ProviderSettingsCard({
  title,
  value,
  onChange,
  baseUrl,
  onBaseUrlChange,
  apiKey,
  onApiKeyChange,
  model,
  onModelChange,
  modelLabel
}: {
  title: string;
  value: ProviderType;
  onChange: (value: ProviderType) => void;
  baseUrl: string;
  onBaseUrlChange: (value: string) => void;
  apiKey: string;
  onApiKeyChange: (value: string) => void;
  model: string;
  onModelChange: (value: string) => void;
  modelLabel: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="form-grid">
        <Tabs aria-label={`${title}类型`}>
          <TabsList>
            <TabsTrigger type="button" active={value === "local"} onClick={() => onChange("local")}>
              本地服务
            </TabsTrigger>
            <TabsTrigger type="button" active={value === "cloud"} onClick={() => onChange("cloud")}>
              云端服务
            </TabsTrigger>
          </TabsList>
        </Tabs>
        <Label>
          <span>接口地址</span>
          <Input value={baseUrl} onChange={(event) => onBaseUrlChange(event.target.value)} />
        </Label>
        <Label>
          <span>API 密钥</span>
          <Input
            value={apiKey}
            onChange={(event) => onApiKeyChange(event.target.value)}
            type="password"
            autoComplete="off"
          />
        </Label>
        <Label>
          <span>{modelLabel}</span>
          <Input value={model} onChange={(event) => onModelChange(event.target.value)} />
        </Label>
      </CardContent>
    </Card>
  );
}

function providerRequestErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof TypeError) {
    return "无法连接后端服务。";
  }
  return fallback;
}
