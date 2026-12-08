import { useCallback, useEffect, useId, useRef, useState } from "react";
import { DropdownMenu } from "@radix-ui/themes";
import { ChevronDown, RefreshCw } from "lucide-react";
import { call } from "./api";

export const providerLabels = {
  compatible: "OpenAI-compatible",
  openai: "OpenAI",
  anthropic: "Anthropic",
  deepseek: "DeepSeek",
  gemini: "Gemini",
};

function endpointOptions(provider, base) {
  if (provider !== "compatible") return [[base, providerLabels[provider]]];
  return [
    [base, "Ollama"],
    ["http://127.0.0.1:1234/v1", "LM Studio"],
    ["http://127.0.0.1:8000/v1", "vLLM"],
  ];
}

function SuggestedField({
  label,
  roleLabel,
  value,
  placeholder,
  options,
  loadOptions,
  onChange,
}) {
  const id = useId();
  const input = useRef(null);
  const [open, setOpen] = useState(false);
  const [revision, refresh] = useState(0);
  const [catalog, setCatalog] = useState(null);
  const first = useRef(null);
  const keyboard = useRef(false);
  useEffect(() => {
    if (!open || !loadOptions) return;
    let active = true;
    setCatalog(null);
    loadOptions().then(
      (items) => {
        if (active) setCatalog({ items });
      },
      (error) => {
        if (active) setCatalog({ items: [], error: String(error) });
      },
    );
    return () => {
      active = false;
    };
  }, [open, loadOptions, revision]);
  useEffect(() => {
    if (open && keyboard.current && catalog?.items.length)
      first.current?.focus();
  }, [open, catalog]);
  function toggle(value) {
    setOpen(value);
    if (!value) {
      setCatalog(null);
      keyboard.current = false;
    }
  }
  const name = roleLabel + " " + label;
  return (
    <div className="field service-field">
      <label htmlFor={id}>{label}</label>
      <div className="input-pair">
        <input
          id={id}
          ref={input}
          value={value || ""}
          aria-label={name}
          placeholder={placeholder}
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown" && !event.nativeEvent.isComposing) {
              event.preventDefault();
              keyboard.current = true;
              toggle(true);
            }
          }}
        />
        <DropdownMenu.Root open={open} onOpenChange={toggle}>
          <DropdownMenu.Trigger>
            <button type="button" aria-label={name + " suggestions"}>
              <ChevronDown size={16} />
            </button>
          </DropdownMenu.Trigger>
          <DropdownMenu.Content
            className="service-suggestions"
            align="end"
            size="1"
            aria-label={name + " suggestions"}
            onCloseAutoFocus={(event) => {
              event.preventDefault();
              input.current?.focus();
            }}
          >
            <DropdownMenu.Label>
              {label === "Endpoint" ? "API base URLs" : "Available models"}
            </DropdownMenu.Label>
            {loadOptions && !catalog?.items.length && (
              <div className="catalog-message" role="status">
                {catalog?.error ||
                  (catalog
                    ? "No matching models. You can type a model ID."
                    : "Loading models…")}
              </div>
            )}
            {(loadOptions ? catalog?.items || [] : options).map(
              ([option, service, display], index) => (
                <DropdownMenu.Item
                  ref={index === 0 ? first : undefined}
                  key={option === null ? "policy:latest" : "id:" + option}
                  onSelect={() => onChange(option)}
                >
                  <span>{display ?? option}</span>
                  <span className="service-option-source">{service}</span>
                </DropdownMenu.Item>
              ),
            )}
            {loadOptions && (
              <>
                <DropdownMenu.Separator />
                <DropdownMenu.Item
                  disabled={!catalog}
                  onSelect={(event) => {
                    event.preventDefault();
                    refresh((n) => n + 1);
                  }}
                >
                  <RefreshCw size={13} /> Refresh model list
                </DropdownMenu.Item>
              </>
            )}
          </DropdownMenu.Content>
        </DropdownMenu.Root>
      </div>
    </div>
  );
}

export function ModelServiceFields({
  role,
  name,
  spec,
  provider,
  endpoints,
  onChange,
}) {
  const keyId = useId();
  const base = endpoints[provider];
  const loadModels = useCallback(async () => {
    const models = await call("model_catalog", {
      role,
      provider,
      endpoint: spec.endpoint || null,
      api_key: spec.api_key || null,
      use_saved: Boolean(spec.has_api_key || spec.api_key_env),
    });
    const choices = models.map(({ id, vision }) => [
      id,
      role === "critic" && vision == null
        ? "Vision unreported"
        : providerLabels[provider],
    ]);
    if (models.some(({ created }) => created != null)) {
      choices.unshift([null, "Each run", "Follow newest dated model"]);
    }
    return choices;
  }, [
    role,
    provider,
    spec.endpoint,
    spec.api_key,
    spec.has_api_key,
    spec.api_key_env,
  ]);
  function update(key, value) {
    const next = { ...spec, [key]: value };
    if (key === "endpoint" && (value || base) !== (spec.endpoint || base)) {
      delete next.has_api_key;
      delete next.api_key_env;
      delete next.api_key;
    }
    if (!value && key !== "model") delete next[key];
    onChange(next);
  }
  function removeKey() {
    const next = { ...spec };
    delete next.api_key;
    delete next.has_api_key;
    delete next.api_key_env;
    onChange(next);
  }
  return (
    <div className="two-fields">
      <SuggestedField
        label="Model ID"
        roleLabel={name}
        value={spec.follow_latest ? "" : spec.model}
        placeholder={
          spec.follow_latest
            ? "Following newest dated model"
            : "Choose or type a model ID"
        }
        loadOptions={loadModels}
        onChange={(value) => {
          const next = { ...spec };
          if (value === null) {
            next.follow_latest = true;
            delete next.model;
          } else {
            delete next.follow_latest;
            next.model = value;
          }
          onChange(next);
        }}
      />
      <SuggestedField
        label="Endpoint"
        roleLabel={name}
        value={spec.endpoint}
        placeholder={base}
        options={endpointOptions(provider, base)}
        onChange={(value) => update("endpoint", value)}
      />
      <div className="field service-field">
        <label htmlFor={keyId}>API key</label>
        <div className="input-pair">
          <input
            id={keyId}
            type="password"
            aria-label={name + " API key"}
            autoComplete="new-password"
            spellCheck={false}
            placeholder={
              spec.has_api_key
                ? "Saved key · paste to replace"
                : spec.api_key_env
                  ? "Existing credential · paste to replace"
                  : "Paste API key"
            }
            value={spec.api_key || ""}
            onChange={(event) => update("api_key", event.target.value)}
          />
          {(spec.has_api_key || spec.api_key_env) && (
            <button
              type="button"
              aria-label={"Remove " + name + " API key"}
              onClick={removeKey}
            >
              Remove
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
