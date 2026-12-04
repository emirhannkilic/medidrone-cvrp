-- Pandoc Lua filter (role C): brings the generated tables into the chapters and keeps the build working before the
-- final results exist.
--
--   ```{.include}
--   tables/summary.md
--   ```
--
-- is replaced by the parsed Markdown of every file listed in the block (paths relative to report/, one per line).
-- experiments/make_figures.py writes those files. A listed file that does not exist yet, or a figure whose image file
-- does not exist yet, becomes a visible "TODO: missing ..." paragraph and a warning on stderr that build.sh counts.

local function exists(path)
  local f = io.open(path, "r")
  if f then f:close() end
  return f ~= nil
end

local function missing(path)
  io.stderr:write("include.lua: missing " .. path .. "\n")
  return pandoc.Para({pandoc.Strong({pandoc.Str("TODO:")}), pandoc.Space(),
                      pandoc.Str("missing " .. path .. " (run experiments/make_figures.py)")})
end

function CodeBlock(block)
  if not block.classes:includes("include") then
    return nil
  end
  local out = pandoc.List()
  for path in block.text:gmatch("[^\r\n]+") do
    if exists(path) then
      local f = io.open(path, "r")
      -- wide columns: rows longer than pandoc's default 72 would make it stretch the table to the full text width
      -- and wrap the cells; with this the columns keep their natural widths
      out:extend(pandoc.read(f:read("a"), "markdown", {columns = 1000}).blocks)
      f:close()
    else
      out:insert(missing(path))
    end
  end
  return out
end

function Figure(fig)
  local src
  fig:walk({Image = function(img) src = img.src end})
  if src and not exists(src) then
    return missing(src)
  end
end
