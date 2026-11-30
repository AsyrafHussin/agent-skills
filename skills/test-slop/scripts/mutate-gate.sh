#!/usr/bin/env bash
# test-slop mutation gate for Laravel / PHP projects.
#
# Proves a test-only change lost nothing: no mutant the old tests killed may survive the new tests.
#
#   mutate-gate.sh baseline 'App\Services\InvoiceService' tests/Feature/Invoices   # before touching the tests
#   ... merge / delete / strengthen tests (change no app code between baseline and check) ...
#   mutate-gate.sh check    'App\Services\InvoiceService' tests/Feature/Invoices   # exit 0 safe, 1 lost a kill, 2 could not compare
#
# Audit mode, nothing edited: arguments after -- go to the test runner, so a check can leave one test out.
#   mutate-gate.sh check 'App\Services\InvoiceService' tests/Feature/Invoices -- --exclude-filter='shows the invoice page'
#
# How it decides: every mutant is either killed or survives. The baseline records the run's identity (engine,
# class, a hash of the mutated source files, the total number of mutants) and the set of survivors. A check
# with the same identity has the same mutants, so "no new survivor" means "every mutant killed before is still
# killed". If the identity differs (app code changed, another engine, another class), the check refuses (exit 2)
# instead of comparing. A timeout counts as killed, as both Pest and Infection count it.
#
# Engine (auto, or TEST_SLOP_ENGINE=pest|infection):
#   pest       vendor/pestphp/pest-plugin-mutate present (runs Pest files and PHPUnit classes alike).
#              Pest's --class is a prefix (App\Models\Order also mutates App\Models\OrderItem); the identity
#              covers every file mutated, so the comparison stays exact.
#   infection  vendor/bin/infection present (plain PHPUnit projects). Test paths become a PHPUnit --filter on
#              their namespace (tests/Unit -> Tests\Unit\), the Laravel PSR-4 default (tests/ -> Tests\).
# Neither:     composer require --dev pestphp/pest-plugin-mutate   (Pest)
#              composer require --dev infection/infection          (PHPUnit)
#
# Environment: TEST_SLOP_DIR (baselines; default .test-slop/mutate), TEST_SLOP_MEMORY (Pest memory_limit;
#              default 2G), TEST_SLOP_PHP_FLAGS (coverage driver flags, shell-quoted, e.g.
#              TEST_SLOP_PHP_FLAGS='-d "zend_extension=/path/to/xdebug.so" -d xdebug.mode=coverage').
# A coverage driver is needed (Xdebug 3 or PCOV); Laravel Herd's bundled Xdebug (macOS) is found automatically.
set -euo pipefail
export LC_ALL=C   # one collation for sort and comm

mode="${1:-}"; class="${2:-}"
if [[ "$mode" != "baseline" && "$mode" != "check" ]] || [[ -z "$class" ]] || (( $# < 3 )); then
  sed -n '2,31p' "$0"; exit 2
fi
shift 2
paths=(); extra=()
while (( $# )); do
  if [[ "$1" == "--" ]]; then shift; extra=("$@"); break; fi
  paths+=("$1"); shift
done
(( ${#paths[@]} )) || { echo "Give at least one test path."; exit 2; }
for o in ${extra[@]+"${extra[@]}"}; do
  [[ "$o" == --parallel* || "$o" == -p ]] && { echo "Do not pass $o: parallel mutation runs report no per-mutant result, so there is nothing to compare. Run serially."; exit 2; }
done

[[ -f vendor/autoload.php ]] || { echo "Run from the project root (vendor/autoload.php not found)."; exit 2; }
for p in "${paths[@]}"; do [[ -e "$p" ]] || { echo "Test path not found: $p"; exit 2; }; done

engine="${TEST_SLOP_ENGINE:-}"
if [[ -z "$engine" ]]; then
  if [[ -d vendor/pestphp/pest-plugin-mutate && -x vendor/bin/pest ]]; then engine=pest
  elif [[ -x vendor/bin/infection ]]; then engine=infection
  else
    echo "No mutation tool. Pest: composer require --dev pestphp/pest-plugin-mutate"
    echo "                   PHPUnit: composer require --dev infection/infection"
    exit 2
  fi
fi

driver=()
if [[ -n "${TEST_SLOP_PHP_FLAGS:-}" ]]; then
  eval "driver=($TEST_SLOP_PHP_FLAGS)"   # the user's own setting; shell quoting keeps paths with spaces whole
elif php -m 2>/dev/null | grep -qi '^pcov$'; then
  driver=()
elif php -m 2>/dev/null | grep -qi '^xdebug$'; then
  driver=(-d xdebug.mode=coverage)   # loaded is not enough: xdebug.mode may be off or debug only
else
  ver=$(php -r 'echo PHP_MAJOR_VERSION.PHP_MINOR_VERSION;')
  herd="/Applications/Herd.app/Contents/Resources/xdebug/xdebug-${ver}-$(uname -m).so"
  if [[ -f "$herd" ]]; then
    driver=(-d "zend_extension=$herd" -d xdebug.mode=coverage)
  else
    echo "No coverage driver: install PCOV or Xdebug, or set TEST_SLOP_PHP_FLAGS."; exit 2
  fi
fi

dir="${TEST_SLOP_DIR:-.test-slop/mutate}"; mkdir -p "$dir"; dir=$(cd "$dir" && pwd)
key=$(tr '\\/' '__' <<< "$class")
work=$(mktemp -d "$dir/run.XXXXXX"); trap 'rm -rf "$work"' EXIT
survivors="$work/survivors"; : > "$survivors"

hash_files() {   # stdin: file paths -> one hash of their contents, in path order
  local f sum=""
  while IFS= read -r f; do [[ -f "$f" ]] && sum+="$f $(cksum < "$f")"$'\n'; done
  cksum <<< "$sum" | awk '{print $1}'
}

if [[ "$engine" == "pest" ]]; then
  # Never --everything: it overrides --class and mutates every covered file.
  out=$(php -d "memory_limit=${TEST_SLOP_MEMORY:-2G}" ${driver[@]+"${driver[@]}"} vendor/bin/pest "${paths[@]}" \
    ${extra[@]+"${extra[@]}"} --mutate --class="$class" --no-cache 2>&1 | sed $'s/\x1b\\[[0-9;]*m//g' || true)
  if grep -qE '"result":"failed"|Tests:.*[0-9]+ failed|FAILED' <<< "$out"; then
    echo "The tests themselves fail: fix them before gating."; tail -20 <<< "$out"; exit 2
  fi
  count() { grep -oE "[0-9]+ $1" <<< "$out" | tail -1 | grep -oE '^[0-9]+' || echo 0; }
  killed=$(( $(count tested) + $(count timeout) )); survived=$(count untested); uncovered=$(count uncovered)
  # Pest prints padded columns in a terminal ("UNTESTED  app/X.php  > Line 34: ...", "Score:     90.00%")
  # and single spaces in its JSON agent output; every pattern takes any run of whitespace.
  total=$(grep -oE '[0-9]+[[:space:]]+Mutations?[[:space:]]+for[[:space:]]+[0-9]+[[:space:]]+Files?' <<< "$out" | head -1 | grep -oE '^[0-9]+' || echo 0)
  score=$(grep -oE 'Score:[[:space:]]+[0-9.]+%' <<< "$out" | tail -1 | grep -oE '[0-9.]+' || true)
  [[ -n "$score" && "$total" -gt 0 ]] || { echo "No complete mutation report in the output. The last lines were:"; tail -20 <<< "$out"; exit 2; }
  (( killed + survived + uncovered == total )) || { echo "Report incomplete: $killed + $survived + $uncovered is not $total mutants."; exit 2; }
  runs=$(grep -oE 'RUN[[:space:]]+[^"[:space:]]+\.php' <<< "$out" | sed -E 's/^RUN[[:space:]]+//' | sort -u || true)
  [[ -n "$runs" ]] || { echo "Pest printed no per-file RUN lines, so the mutated files are unknown. The last lines were:"; tail -20 <<< "$out"; exit 2; }
  source_id=$(hash_files <<< "$runs")
  { grep -oE '(UNTESTED|UNCOVERED)[[:space:]]+[^"[:space:]]+[[:space:]]+>[[:space:]]+Line[[:space:]]+[0-9]+:[[:space:]]+[A-Za-z0-9_]+[[:space:]]+-[[:space:]]+ID:[[:space:]]+[0-9a-f]+' <<< "$out" \
    | sed -E 's/^(UNTESTED|UNCOVERED)[[:space:]]+//; s/[[:space:]]+/ /g' || true; } | sort -u > "$survivors"
  parsed=$(grep -c . "$survivors" || true)
  (( parsed == survived + uncovered )) || { echo "Parsed $parsed surviving mutants but Pest reports $((survived + uncovered)): output format not understood."; exit 2; }
else
  file=$(php -r 'require "vendor/autoload.php"; echo (new ReflectionClass($argv[1]))->getFileName();' "$class" 2>/dev/null) \
    || { echo "Cannot find the file of $class through the autoloader."; exit 2; }
  root=$(pwd)
  [[ -f phpunit.xml || -f phpunit.xml.dist || -f phpunit.dist.xml ]] || { echo "No phpunit.xml in $root."; exit 2; }
  # tests/Feature/Invoices -> Tests\\Feature\\Invoices\\ ; tests/Unit/FooTest.php -> Tests\\Unit\\FooTest
  filter=""
  for p in "${paths[@]}"; do
    [[ "$p" == tests* || "$p" == ./tests* ]] || { echo "Infection mode maps tests/ to the Tests\\ namespace; $p is outside tests/."; exit 2; }
    ns=$(sed -E 's#^\./##; s#/$##; s#\.php$##; s#^tests#Tests#; s#/#\\\\#g' <<< "$p")
    [[ "$p" == *.php ]] || ns="$ns\\\\"
    filter+="${filter:+|}${ns}"
  done
  cfg="$work/infection.json5"; log="$work/infection.log.json"
  php -r 'echo json_encode(["source" => ["directories" => [dirname($argv[1])]],
      "phpUnit" => ["configDir" => $argv[2], "customPath" => $argv[2] . "/vendor/bin/phpunit"],
      "tmpDir" => $argv[3] . "/tmp", "logs" => ["json" => $argv[4]]], JSON_UNESCAPED_SLASHES), "\n";' \
    "$file" "$root" "$work" "$log" > "$cfg"
  # Infection 0.33.1+ parses --test-framework-options as console input, which unescapes backslashes once more.
  iv=$(php -d auto_prepend_file= vendor/bin/infection --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true)
  if [[ -n "$iv" ]] && php -r 'exit(version_compare($argv[1], "0.33.1", ">=") ? 0 : 1);' "$iv"; then filter=${filter//\\/\\\\}; fi
  # --filter limits the mutated source file (Infection 0.32+; deprecated from 0.34 but still honoured).
  # auto_prepend_file is cleared: Infection 0.35+ refuses to run with one set (Laravel Herd sets one).
  out=$(php -d auto_prepend_file= vendor/bin/infection run --configuration="$cfg" --filter="$file" --test-framework-options="--filter=^(${filter})${extra[*]:+ ${extra[*]}}" \
    --initial-tests-php-options="${driver[*]:-}" --with-uncovered --threads=max --no-progress --no-interaction 2>&1 || true)
  if grep -q "must be in a passing state" <<< "$out"; then
    echo "The tests themselves fail (Infection runs them in random order, as its message says): fix them before gating."; exit 2
  fi
  source_id=$(printf '%s\n' "$file" | hash_files)
  if [[ -f "$log" ]]; then
    read -r killed survived uncovered score total < <(php -r '
      $log = json_decode(file_get_contents($argv[1]), true); $s = $log["stats"];
      $id = fn ($m) => $m["mutator"]["originalFilePath"] . " > Line " . $m["mutator"]["originalStartLine"] . ": "
          . $m["mutator"]["mutatorName"] . " - ID: " . substr(md5($m["diff"] ?? ""), 0, 16);
      $rows = array_unique(array_map($id, array_merge($log["escaped"] ?? [], $log["uncovered"] ?? [])));
      file_put_contents($argv[2], $rows ? implode("\n", $rows) . "\n" : "");
      echo $s["killedCount"] + $s["timeOutCount"], " ", $s["escapedCount"], " ", $s["notCoveredCount"], " ", $s["msi"], " ", $s["totalMutantsCount"], "\n";
    ' "$log" "$survivors")
    sort -u -o "$survivors" "$survivors"
    parsed=$(grep -c . "$survivors" || true)
    (( parsed == survived + uncovered )) || { echo "Parsed $parsed surviving mutants but Infection reports $((survived + uncovered))."; exit 2; }
  elif grep -q "No source code" <<< "$out"; then
    killed=0; survived=0; uncovered=0; score=0; total=0   # the tests given do not run the class at all
    echo "ALL" > "$survivors"
  else
    echo "No Infection log. The last lines were:"; tail -20 <<< "$out"; exit 2
  fi
fi

identity="engine=$engine class=$class source=$source_id mutants=$total"
line="killed=$killed survived=$survived uncovered=$uncovered score=$score"
base="$dir/$key.base"; base_survivors="$dir/$key.survivors"

if [[ "$mode" == "baseline" ]]; then
  if (( killed == 0 )); then
    echo "The tests given kill no mutant of $class ($line): there is nothing to protect, or the paths are wrong."; exit 2
  fi
  printf '%s\n%s\npaths=%s\n' "$identity" "$line" "${paths[*]}" > "$work/base"
  mv "$work/base" "$base"; mv "$survivors" "$base_survivors"   # written whole, then moved into place
  echo "Baseline for $class: $line ($total mutants)"
  exit 0
fi

[[ -f "$base" && -f "$base_survivors" ]] || { echo "No baseline for $class. Run: $0 baseline '$class' ${paths[*]}"; exit 2; }
was_identity=$(sed -n 1p "$base"); was_line=$(sed -n 2p "$base"); was_paths=$(sed -n 3p "$base")
echo "Before: $was_line"
echo "After:  $line"
[[ "$was_paths" == "paths=${paths[*]}" ]] || echo "Note: baseline ran ${was_paths#paths=}; this check runs ${paths[*]}."
(( ${#extra[@]} )) && echo "Runner options for this check: ${extra[*]}"
was_killed=$(grep -oE '^killed=[0-9]+' <<< "$was_line" | cut -d= -f2)

if grep -qx ALL "$survivors"; then
  echo "FAIL: the tests given no longer run $class at all; all $was_killed kills are lost."; exit 1
fi
if [[ "$identity" != "$was_identity" ]]; then
  echo "Cannot compare: the mutants are not the same run."
  echo "  baseline: $was_identity"
  echo "  now:      $identity"
  echo "App code, the engine or the class changed since the baseline. Gate test-only changes; re-baseline after app changes."
  exit 2
fi

lost=$(comm -13 "$base_survivors" "$survivors")   # survive now, did not survive before
lost_n=$(grep -c . <<< "$lost" || true)
if (( lost_n > 0 || killed < was_killed )); then
  (( lost_n >= was_killed - killed )) || lost_n=$(( was_killed - killed ))
  echo "FAIL: $lost_n mutant(s) the old tests killed now survive. Put back or strengthen a test."
  [[ -n "$lost" ]] && head -20 <<< "$lost" | sed 's/^/  /'
  exit 1
fi
echo "PASS: same $total mutants, and every one killed before is still killed."
