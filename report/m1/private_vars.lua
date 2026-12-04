-- Fills in values that must not be committed (ARCHITECTURE.md D10), such as the student-ID digits of the seed.
-- In Markdown write [placeholder]{.private key=seed_digits}; the value comes from the metadata, i.e. from
-- report/private.yaml (never committed). If the key is missing, the placeholder stays in bold with "TODO:" in
-- front of it, so a missing value shows up in the PDF instead of disappearing.
local meta = {}

return {
  { Meta = function(m) meta = m end },   -- separate pass: by default pandoc visits Meta after the inlines
  {
    Span = function(el)
      if not el.classes:includes("private") then return nil end
      local value = meta[el.attributes.key]
      if value == nil then
        local out = pandoc.Inlines({ pandoc.Str("TODO:"), pandoc.Space() })
        out:extend(el.content)
        return pandoc.Strong(out)
      end
      return pandoc.Str(pandoc.utils.stringify(value))
    end,
  },
}
