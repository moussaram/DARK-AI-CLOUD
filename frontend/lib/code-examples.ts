import type { Snippet } from '@/components/ui/code-block';
import type { AIModel } from '@/types';

// URL publique PRÉVISIONNELLE de l'API (contrat à valider lors du développement du backend).
export const PUBLIC_API_URL = 'https://api.darkai.cloud';

export function chatSnippets(model = 'dark-text-01', prompt = 'Hello, explain artificial intelligence.'): Snippet[] {
  return [
    {
      label: 'cURL',
      code: `curl ${PUBLIC_API_URL}/v1/chat/completions \\
  -H "Authorization: Bearer YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "${model}",
    "messages": [
      {
        "role": "user",
        "content": "${prompt}"
      }
    ]
  }'`,
    },
    {
      label: 'Python',
      code: `import requests

response = requests.post(
    "${PUBLIC_API_URL}/v1/chat/completions",
    headers={"Authorization": "Bearer YOUR_API_KEY"},
    json={
        "model": "${model}",
        "messages": [{"role": "user", "content": "${prompt}"}],
    },
    timeout=60,
)
response.raise_for_status()
print(response.json()["choices"][0]["message"]["content"])`,
    },
    {
      label: 'JavaScript',
      code: `const response = await fetch("${PUBLIC_API_URL}/v1/chat/completions", {
  method: "POST",
  headers: {
    Authorization: "Bearer YOUR_API_KEY",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    model: "${model}",
    messages: [{ role: "user", content: "${prompt}" }],
  }),
});

if (!response.ok) throw new Error("Erreur " + response.status);
const data = await response.json();
console.log(data.choices[0].message.content);`,
    },
  ];
}

export function imageSnippets(model = 'dark-image-01', prompt = 'A futuristic data center at night, blue light'): Snippet[] {
  return [
    {
      label: 'cURL',
      code: `curl ${PUBLIC_API_URL}/v1/images/generations \\
  -H "Authorization: Bearer YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "${model}",
    "prompt": "${prompt}",
    "size": "1024x1024",
    "n": 1
  }'`,
    },
    {
      label: 'Python',
      code: `import requests

response = requests.post(
    "${PUBLIC_API_URL}/v1/images/generations",
    headers={"Authorization": "Bearer YOUR_API_KEY"},
    json={"model": "${model}", "prompt": "${prompt}", "size": "1024x1024", "n": 1},
    timeout=120,
)
response.raise_for_status()
print(response.json()["data"][0]["url"])`,
    },
    {
      label: 'JavaScript',
      code: `const response = await fetch("${PUBLIC_API_URL}/v1/images/generations", {
  method: "POST",
  headers: {
    Authorization: "Bearer YOUR_API_KEY",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    model: "${model}",
    prompt: "${prompt}",
    size: "1024x1024",
    n: 1,
  }),
});

const data = await response.json();
console.log(data.data[0].url);`,
    },
  ];
}

export function videoSnippets(model = 'dark-video-01', prompt = 'A drone flight over a glowing city'): Snippet[] {
  return [
    {
      label: 'cURL',
      code: `# 1. Créer une tâche de génération
curl ${PUBLIC_API_URL}/v1/videos/generations \\
  -H "Authorization: Bearer YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "${model}",
    "prompt": "${prompt}",
    "duration_seconds": 5,
    "resolution": "720p"
  }'

# 2. Consulter le statut de la tâche
curl ${PUBLIC_API_URL}/v1/videos/JOB_ID \\
  -H "Authorization: Bearer YOUR_API_KEY"`,
    },
    {
      label: 'Python',
      code: `import time
import requests

headers = {"Authorization": "Bearer YOUR_API_KEY"}
job = requests.post(
    "${PUBLIC_API_URL}/v1/videos/generations",
    headers=headers,
    json={"model": "${model}", "prompt": "${prompt}", "duration_seconds": 5, "resolution": "720p"},
    timeout=60,
).json()

while True:
    status = requests.get(
        f"${PUBLIC_API_URL}/v1/videos/{job['job_id']}", headers=headers, timeout=60
    ).json()
    if status["status"] in ("completed", "failed"):
        break
    time.sleep(5)

print(status.get("url") or status.get("error"))`,
    },
    {
      label: 'JavaScript',
      code: `const headers = {
  Authorization: "Bearer YOUR_API_KEY",
  "Content-Type": "application/json",
};

const job = await (
  await fetch("${PUBLIC_API_URL}/v1/videos/generations", {
    method: "POST",
    headers,
    body: JSON.stringify({
      model: "${model}",
      prompt: "${prompt}",
      duration_seconds: 5,
      resolution: "720p",
    }),
  })
).json();

let status;
do {
  await new Promise((resolve) => setTimeout(resolve, 5000));
  status = await (
    await fetch("${PUBLIC_API_URL}/v1/videos/" + job.job_id, { headers })
  ).json();
} while (!["completed", "failed"].includes(status.status));

console.log(status.url ?? status.error);`,
    },
  ];
}

export function snippetsForModel(model: AIModel): Snippet[] {
  switch (model.category) {
    case 'image':
      return imageSnippets(model.id);
    case 'video':
      return videoSnippets(model.id);
    default:
      return chatSnippets(model.id);
  }
}
