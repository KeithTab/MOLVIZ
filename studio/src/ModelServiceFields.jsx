import { useId, useRef, useState } from "react";
import { DropdownMenu } from "@radix-ui/themes";
import { ChevronDown } from "lucide-react";

export const providerLabels = {
  compatible: "OpenAI-compatible",
  openai: "OpenAI",
  anthropic: "Anthropic",
  deepseek: "DeepSeek",
  gemini: "Gemini",
};

// Examples use the IDs expected by each service. Local servers may expose aliases.
const hostedModels = {
  openai: { vision: ["gpt-4.1-mini", "gpt-4.1"] },
  anthropic: { vision: ["claude-haiku-5-5", "claude-sonnet-5-5"] },
  deepseek: { vision: ["deepseek-flash"], text: ["deepseek-v4-pro"] },
  gemini: { vision: ["gemini-3.5-flash-lite", "gemini-3.5-flash"] },
};

function suggestions(provider, endpoint, defaultUrl, role) {
  const services =
    provider === "compatible"
      ? [
          {
            name: "Ollama",
            url: defaultUrl,
            vision: ["gemma3:4b", "gemma3:12b"],
            text: ["qwen3:8b"],
          },
          {
            name: "LM Studio",
            url: "http://127.0.0.1:1234/v1",
            vision: ["google/gemma-3-4b"],
          },
          {
            name: "vLLM",
            url: "http://127.0.0.1:8000/v1",
            vision: ["Qwen/Qwen2.5-VL-3B-Instruct"],
          },
        ]
      : [
          {
            name: providerLabels[provider],
            url: defaultUrl,
            ...hostedModels[provider],
          },
        ];
  const base = (endpoint || defaultUrl)
    .replace(/\/+$/, "")
    .replace("://localhost:", "://127.0.0.1:");
  const match = services.find((service) => service.url === base);
  return {
    endpoints: services.map(({ url, name }) => [url, name]),
    models: (match ? [match] : services).flatMap(
      ({ name, vision, text = [] }) =>
        (role === "critic" ? vision : [...vision, ...text]).map((id) => [
          id,
          name,
        ]),
    ),
  };
}

function SuggestedField({
  label,
  roleLabel,
  value,
  placeholder,
  options,
  onChange,
}) {
  const id = useId();
  const input = useRef(null);
  const [open, setOpen] = useState(false);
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
              setOpen(true);
            }
          }}
        />
        <DropdownMenu.Root open={open} onOpenChange={setOpen}>
          <DropdownMenu.Trigger>
            <button type="button" aria-label={name + " suggestions"}>
              <ChevronDown size={16} />
            </button>
          </DropdownMenu.Trigger>
          <DropdownMenu.Content
            align="end"
            size="1"
            aria-label={name + " suggestions"}
            onCloseAutoFocus={(event) => {
              event.preventDefault();
              input.current?.focus();
            }}
          >
            <DropdownMenu.Label>
              {label === "Endpoint" ? "API base URLs" : "Example model IDs"}
            </DropdownMenu.Label>
            {options.map(([option, service]) => (
              <DropdownMenu.Item key={option} onSelect={() => onChange(option)}>
                <span>{option}</span>
                <span className="service-option-source">{service}</span>
              </DropdownMenu.Item>
            ))}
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
  const base = endpoints[provider];
  const options = suggestions(provider, spec.endpoint, base, role);
  function update(key, value) {
    const next = { ...spec, [key]: value };
    if (!value && key !== "model") delete next[key];
    onChange(next);
  }
  return (
    <div className="two-fields">
      <SuggestedField
        label="Model ID"
        roleLabel={name}
        value={spec.model}
        placeholder="Choose or type a model ID"
        options={options.models}
        onChange={(value) => update("model", value)}
      />
      <SuggestedField
        label="Endpoint"
        roleLabel={name}
        value={spec.endpoint}
        placeholder={base}
        options={options.endpoints}
        onChange={(value) => update("endpoint", value)}
      />
      <label className="field">
        <span>API key environment variable</span>
        <input
          value={spec.api_key_env || ""}
          onChange={(event) => update("api_key_env", event.target.value)}
        />
      </label>
    </div>
  );
}
