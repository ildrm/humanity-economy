(() => {
  "use strict";
  const filter = document.getElementById("countryFilter");
  const sections = [...document.querySelectorAll("[data-country]")];
  const applyFilter = () => {
    const selected = filter.value;
    sections.forEach((section) => {
      section.hidden = selected !== "all" && section.dataset.country !== selected;
    });
    if (selected !== "all") {
      document.getElementById(`country-${selected}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };
  filter.addEventListener("change", applyFilter);
  document.querySelectorAll(".country-chip").forEach((button) => {
    button.addEventListener("click", () => {
      filter.value = button.dataset.country;
      applyFilter();
    });
  });
  const disclosureState = new WeakMap();
  window.addEventListener("beforeprint", () => {
    document.querySelectorAll("details").forEach((details) => {
      disclosureState.set(details, details.open);
      details.open = true;
    });
  });
  window.addEventListener("afterprint", () => {
    document.querySelectorAll("details").forEach((details) => {
      details.open = disclosureState.get(details) ?? details.open;
    });
  });
})();
