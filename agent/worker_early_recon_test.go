package agent

import (
	"context"
	"encoding/json"
	"strings"
	"testing"

	actool "github.com/Autumn-27/norma/tool"
)

func TestEarlyWebReconGuidanceRequiresSkillTool(t *testing.T) {
	other := readTool("list_assets", "list assets", obj(nil), func(context.Context, json.RawMessage) (actool.Result, error) {
		return actool.Result{}, nil
	})
	if got := earlyWebReconGuidance([]actool.CoreTool{other}); got != "" {
		t.Fatalf("guidance sent without Skill tool: %q", got)
	}

	skill := readTool("Skill", "load a skill", obj(nil), func(context.Context, json.RawMessage) (actool.Result, error) {
		return actool.Result{}, nil
	})
	got := earlyWebReconGuidance([]actool.CoreTool{other, skill})
	for _, required := range []string{
		"name=bb-recon",
		"authorized scope",
		"no adequate asset/operation inventory",
		"before broad probing or vulnerability tests",
		"narrow intent, non-web target, or unavailable bb-recon",
	} {
		if !strings.Contains(got, required) {
			t.Errorf("missing launch guard %q", required)
		}
	}
}
