# Source once in Fish. Only noca-auto opts in to tool approval.
# Optional: source ./scripts/noca-auto.fish --watch EXISTING_TASK_ID
if not test -x "$HOME/.local/bin/noca"
    echo 'NOCA was not found in ~/.local/bin. No changes made.' >&2
    return 1
end
for dependency in jq uuidgen funcsave
    if not type -q $dependency
        echo "Missing $dependency. No changes made." >&2
        return 1
    end
end

# Refuse to replace an existing Fish definition.
if test -e "$__fish_config_dir/functions/noca-auto.fish"; or functions -q noca-auto
    echo "noca-auto already exists. Review the installed function before changing it." >&2
    return 1
end

function noca-auto --description 'Start a pre-approved NOCA task on nemotron-3 and print its answer'
    set -l cli "$HOME/.local/bin/noca"
    set -l target nemotron-3
    set -l id
    set -l usage 'Usage: noca-auto "your task"  |  noca-auto --watch TASK_ID'
    if not type -q jq
        echo 'Missing jq. No task started.' >&2
        return 1
    end
    if test (count $argv) -eq 0; or test "$argv[1]" = --help
        echo "$usage"
        echo 'New tasks pre-approve tools. --watch only reads an existing task.'
        return 0
    else if test "$argv[1]" = --watch
        if test (count $argv) -ne 2; or not string match -qr -- '^[a-zA-Z0-9][a-zA-Z0-9_.-]*$' "$argv[2]"
            echo "$usage" >&2
            return 2
        end
        set id "$argv[2]"
    else
        if test (count $argv) -ne 1; or not string match -qr -- '[^[:space:]]' "$argv[1]"; or string match -q -- '--*' "$argv[1]"
            echo "$usage" >&2
            return 2
        end
        set -l unique (command uuidgen)
        or return 1
        set id "auto-$unique"
        "$cli" task start "$target" --task-id "$id" --approve-tools --query "$argv[1]" >&2
        or begin
            echo "Launch not confirmed. Check with noca-auto --watch $id" >&2
            return 1
        end
    end

    printf 'Watching %s on %s. Ctrl-C ends the local wait.\n' "$id" "$target" >&2
    printf 'Check again later with noca-auto --watch %s\n' "$id" >&2
    set -l previous ''
    set -l failures 0
    set -l last_report 0
    while true
        # The CLI returns the task at the root. Also accept a wrapped result.
        # Take only the top-level status, never an individual step status.
        set -l report ("$cli" task result "$target" --task-id "$id" | command jq -er --arg expected "$id" '
            (.data // .) |
            select((.task_id // $expected) == $expected) |
            (.status // .state) as $s |
            select(($s | type) == "string") |
            $s, ((.used_requests // 0) | tostring),
            (if $s == "succeeded" or $s == "completed" then
                .final.conclusion // .final.output // .steps[-1].output.conclusion // ""
            elif $s == "awaiting_input" or $s == "awaiting_feedback" then
                (.requests // [])[] | select(.status == "pending") |
                {id, question: .payload.question, approvals: .payload.approvals} | tojson
            elif $s == "failed" or $s == "stopped" or $s == "interrupted" or $s == "paused" then
                .final.conclusion // .error // .steps[-1].error // "See the task details."
            else empty end |
             if type == "string" then . else tojson end |
             explode | map(select(. == 9 or . == 10 or (. >= 32 and (. < 127 or . > 159)))) | implode)
        ')
        if test (count $report) -lt 2
            set failures (math "$failures + 1")
            if test $failures -ge 3
                echo "Could not read NOCA status. Try noca-auto --watch $id" >&2
                return 1
            end
            sleep 2; or return 130
            continue
        end
        set failures 0
        set -l phase "$report[1]"
        set -l requests "$report[2]"
        switch "$phase"
            case succeeded completed
                if not set -q report[3]; or not string match -qr -- '[^[:space:]]' $report[3..-1]
                    echo "Task succeeded without a conclusion. Inspect noca task result $target --task-id $id" >&2
                    return 1
                end
                printf 'Completed in %s model requests.\n' "$requests" >&2
                printf '%s\n' $report[3..-1]
                return 0
            case starting planning running pausing assessing queued pending
                set -l now (date +%s)
                if test "$phase" != "$previous"; or test (math "$now - $last_report") -ge 15
                    printf '%s (%s model requests)\n' "$phase" "$requests" >&2
                    set previous "$phase"
                    set last_report "$now"
                end
                sleep 3; or return 130
            case '*'
                printf 'NOCA task %s: %s\n' "$id" "$phase" >&2
                if set -q report[3]
                    printf '%s\n' $report[3..-1] >&2
                end
                echo "Inspect with noca task status $target --task-id $id" >&2
                if contains -- "$phase" awaiting_input awaiting_feedback paused interrupted
                    return 2
                end
                return 1
        end
    end
end

# funcsave stores only the function above. Installation never starts a new task.
funcsave noca-auto; or return 1
echo 'Saved noca-auto for this and future Fish sessions.' >&2
if test (count $argv) -eq 2; and test "$argv[1]" = --watch
    noca-auto --watch "$argv[2]"
end
