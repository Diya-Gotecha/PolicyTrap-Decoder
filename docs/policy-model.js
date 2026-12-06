// Load the model only after an explicit user request. No question leaves this worker.
import { env, pipeline } from "https://cdn.jsdelivr.net/npm/@xenova/transformers@2.17.2/dist/transformers.min.js";

env.allowLocalModels = false;
env.backends.onnx.wasm.numThreads = 1;
const labels = ["surgery", "nursing", "diagnostics", "ICU", "medicines", "room", "other"];
let classifier;

self.onmessage = async ({data}) => {
  try {
    if (!classifier) {
      self.postMessage({type: "status", text: "Loading the model on this device…"});
      classifier = await pipeline("text2text-generation", "Xenova/flan-t5-small", {
        revision: "311454e83bc784267fd7eef5940ee854144abbec",
        quantized: true,
        progress_callback(event) {
          if (event.status === "progress" && event.total > 1024 * 1024) {
            self.postMessage({type: "status", text: "Loading model file · " + Math.round(event.progress) + "%"});
          }
        }
      });
    }
    const prompt = "Classify this hospital bill question. Choose the most relevant category: " +
      labels.join(", ") + ". Question: " + data.question + " Category:";
    const [result] = await classifier(prompt, {max_new_tokens: 8, do_sample: false});
    const answer = result.generated_text.trim().toLowerCase().replace(/[.!]$/, "");
    const index = labels.findIndex(label => label.toLowerCase() === answer);
    self.postMessage({type: "result", index: index >= 0 && index < 6 ? index : -1});
  } catch {
    self.postMessage({type: "failure"});
  }
};
