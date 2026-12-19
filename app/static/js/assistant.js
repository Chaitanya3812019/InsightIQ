/* AI assistant page: insights, chat, connection test. */
(function () {
  "use strict";
  var root = document.getElementById("assistant");
  var datasetId = root.dataset.datasetId;
  var aiOn = root.dataset.ai === "yes";

  function $(id) { return document.getElementById(id); }

  function addBubble(text, kind, source) {
    var bubble = IQ.make("div", "bubble " + (kind === "user" ? "bubble-user" : "bubble-bot"), text);
    if (source) { bubble.appendChild(IQ.make("small", null, source === "ai" ? "Written by AI" : "Offline analyst")); }
    $("chat").appendChild(bubble);
    $("chat").scrollTop = $("chat").scrollHeight;
  }

  function renderInsights(result) {
    var box = $("insights-box");
    box.textContent = "";
    box.className = "";
    if (result.notice) { box.appendChild(IQ.make("div", "alert alert-warning py-2 small", result.notice)); }
    box.appendChild(IQ.make("h6", null, "Insights"));
    var list = IQ.make("ul", "insight-list");
    result.insights.forEach(function (t) { list.appendChild(IQ.make("li", null, t)); });
    box.appendChild(list);
    if (result.recommendations.length) {
      box.appendChild(IQ.make("h6", null, "Recommendations"));
      var recs = IQ.make("ul", "insight-list");
      result.recommendations.forEach(function (t) { recs.appendChild(IQ.make("li", null, t)); });
      box.appendChild(recs);
    }
    $("ai-mode").textContent = result.source === "ai" ? "Written by AI" : "Offline analyst";
  }

  function ask() {
    var input = $("question");
    var question = input.value.trim();
    if (question.length < 3) { return; }
    addBubble(question, "user");
    input.value = "";
    IQ.request("/api/datasets/" + datasetId + "/ask", { question: question })
      .then(function (result) {
        addBubble(result.answer + (result.notice ? "\n(" + result.notice + ")" : ""), "bot", result.source);
        var empty = $("no-history");
        if (empty) { empty.textContent = "Saved. Reload the page to see it in this list."; }
      })
      .catch(function (error) { addBubble("Error: " + error.message, "bot"); });
  }

  $("insights-btn").addEventListener("click", function () {
    $("insights-box").textContent = "Thinking...";
    IQ.request("/api/datasets/" + datasetId + "/insights", {})
      .then(renderInsights)
      .catch(function (error) { $("insights-box").textContent = error.message; });
  });
  $("ask-btn").addEventListener("click", ask);
  $("question").addEventListener("keydown", function (e) { if (e.key === "Enter") { ask(); } });
  document.querySelectorAll("#chips .chip").forEach(function (chip) {
    chip.addEventListener("click", function () { $("question").value = chip.textContent; ask(); });
  });
  $("test-ai-btn").addEventListener("click", function () {
    var box = $("ai-test-result");
    box.className = "alert alert-info";
    box.textContent = "Testing...";
    IQ.request("/api/ai/test", {}).then(function (result) {
      box.className = "alert " + (result.ok ? "alert-success" : "alert-warning");
      box.textContent = result.message;
    }).catch(function (error) { box.className = "alert alert-danger"; box.textContent = error.message; });
  });

  $("ai-mode").textContent = aiOn ? "AI connected" : "Offline analyst";
  addBubble("Hi! Ask me about revenue, profit, products, categories, regions, growth or the forecast.", "bot");
})();
