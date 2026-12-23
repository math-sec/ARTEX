package agent

import (
	"context"
	"encoding/json"
	"strings"
	"testing"

	"github.com/Autumn-27/artex/db"
	actool "github.com/Autumn-27/norma/tool"
)

func specialistTestTool(name string) actool.CoreTool {
	return readTool(name, "fixture", obj(nil), func(context.Context, json.RawMessage) (actool.Result, error) {
		return actool.Result{}, nil
	})
}

func specialistTestIntent(summary, extra string) *db.Node {
	payload, _ := json.Marshal(map[string]string{"summary": summary, "prior_fact": extra})
	return &db.Node{ID: 1, Payload: payload}
}

func TestSpecialistSkillGuidanceForAssignedClass(t *testing.T) {
	tools := []actool.CoreTool{specialistTestTool("Skill")}
	names := []string{"hunt-graphql", "hunt-idor", "hunt-sqli", "hunt-xss"}
	intent := specialistTestIntent("Test GraphQL IDOR/BOLA with two owned accounts", "")
	got := specialistSkillGuidance(intent, names, tools)
	for _, want := range []string{"hunt-graphql", "hunt-idor", `Skill {"name": "hunt-graphql"}`, "Before testing each listed class", "does not broaden"} {
		if !strings.Contains(got, want) {
			t.Errorf("guidance missing %q: %q", want, got)
		}
	}
	for _, unwanted := range []string{"hunt-sqli", "hunt-xss"} {
		if strings.Contains(got, unwanted) {
			t.Errorf("guidance included unrelated skill %q: %q", unwanted, got)
		}
	}
}

func TestSpecialistSkillGuidanceOnlyUsesVisibleMatchingSummary(t *testing.T) {
	tools := []actool.CoreTool{specialistTestTool("Skill")}
	cases := []struct {
		name   string
		intent *db.Node
		names  []string
		tools  []actool.CoreTool
		want   string
	}{
		{"no match", specialistTestIntent("Map the scoped asset surface", ""), []string{"hunt-graphql"}, tools, ""},
		{"not visible", specialistTestIntent("Test GraphQL authorization", ""), []string{"hunt-idor"}, tools, ""},
		{"no Skill tool", specialistTestIntent("Test GraphQL authorization", ""), []string{"hunt-graphql"}, []actool.CoreTool{specialistTestTool("list_assets")}, ""},
		{"prior fact only", specialistTestIntent("Review current endpoint inventory", "GraphQL was found earlier"), []string{"hunt-graphql"}, tools, ""},
		{"word boundary", specialistTestIntent("Inspect PostgreSQL service metadata", ""), []string{"hunt-sqli"}, tools, ""},
		{"punctuated class", specialistTestIntent("Check cross-user authorization", ""), []string{"hunt-idor"}, tools, "hunt-idor"},
		{"explicit injection", specialistTestIntent("Test SQL injection on an owned fixture", ""), []string{"hunt-sqli"}, tools, "hunt-sqli"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := specialistSkillGuidance(tc.intent, tc.names, tc.tools)
			if tc.want == "" && got != "" {
				t.Fatalf("unexpected guidance: %q", got)
			}
			if tc.want != "" && !strings.Contains(got, tc.want) {
				t.Fatalf("guidance %q missing %q", got, tc.want)
			}
		})
	}
}
