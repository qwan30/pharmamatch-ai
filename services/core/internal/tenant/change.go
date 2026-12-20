package tenant

import (
	"bytes"
	"context"
	"encoding/json"
	"net/mail"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"time"
	_ "time/tzdata"
	"unicode/utf8"
)

var code = regexp.MustCompile("^[a-zA-Z0-9_-]{1,40}$")
var slug = regexp.MustCompile("^[a-z][a-z0-9-]{2,39}$")
var positive = regexp.MustCompile("^[1-9][0-9]{0,18}$")
var invalid = Problem("INVALID", 422)

func text(s string) bool {
	return s != "" && s == strings.TrimSpace(s) && utf8.RuneCountInString(s) <= 160 && !strings.ContainsRune(s, 0)
}
func validRoles(roles []string) bool {
	valid := []string{"Admin", "Buyer", "Approver", "Reviewer", "Catalog", "Finance", "Auditor", "Warehouse", "Operator"}
	if len(roles) == 0 || len(roles) > len(valid) {
		return false
	}
	for i, r := range roles {
		if !slices.Contains(valid, r) || slices.Contains(roles[:i], r) {
			return false
		}
	}
	return true
}
func parse(body []byte, value any, n int) bool {
	var keys map[string]json.RawMessage
	if json.Unmarshal(body, &keys) != nil || len(keys) != n {
		return false
	}
	for k, v := range keys {
		if string(v) == "null" || k == "" || k[0] < 'a' || k[0] > 'z' {
			return false
		}
	}
	decoder := json.NewDecoder(bytes.NewReader(body))
	decoder.DisallowUnknownFields()
	return decoder.Decode(value) == nil
}
func stale(expected, version int64, err error) error {
	if err != nil {
		return err
	}
	if expected != version {
		return &Failure{Code: "STALE_VERSION", Status: 409, Current: version}
	}
	return nil
}
func change(ctx context.Context, t *db.TenantTx, r Request) ([]byte, error) {
	x := t.Queries()
	switch r.Operation {
	case "selectOrganization":
		if !parse(r.Body, &struct{}{}, 0) {
			return nil, invalid
		}
		return json.Marshal(map[string]string{"id": t.ID()})
	case "createOrganization":
		var v struct{ Name, Slug string }
		if !parse(r.Body, &v, 2) || !text(v.Name) || !slug.MatchString(v.Slug) {
			return nil, invalid
		}
		raw, e := x.CreateOrg(ctx, q.CreateOrgParams{ID: t.ID(), Name: v.Name, Slug: v.Slug})
		if e != nil {
			return nil, e
		}
		_, e = x.AddMember(ctx, q.AddMemberParams{TenantID: t.ID(), UserID: r.User.ID, DisplayName: r.User.Name, Roles: []string{"Admin"}})
		return raw, e
	case "editSettings":
		var v struct {
			Name, Timezone, Language string
			TokenLimit, Concurrency  int32
		}
		if !parse(r.Body, &v, 5) || !text(v.Name) || !text(v.Timezone) || !slices.Contains([]string{"vi", "en"}, v.Language) || v.TokenLimit < 1 || v.TokenLimit > 10000000 || v.Concurrency < 1 || v.Concurrency > 32 {
			return nil, invalid
		}
		if _, e := time.LoadLocation(v.Timezone); e != nil || v.Timezone == "Local" {
			return nil, invalid
		}
		current, e := x.OrgLock(ctx, t.ID())
		if e = stale(r.Version, current, e); e != nil {
			return nil, e
		}
		return x.UpdateSettings(ctx, q.UpdateSettingsParams{ID: t.ID(), Version: r.Version, Name: v.Name, Timezone: v.Timezone, Language: v.Language, TokenLimit: v.TokenLimit, Concurrency: v.Concurrency})
	case "addMember":
		var v struct {
			Email string
			Roles []string
		}
		if !parse(r.Body, &v, 2) || !validRoles(v.Roles) {
			return nil, invalid
		}
		addr, e := mail.ParseAddress(v.Email)
		if e != nil || addr.Address != v.Email {
			return nil, invalid
		}
		id, name, e := t.Invitee(ctx, r.User.Issuer, strings.ToLower(v.Email))
		if e != nil {
			return nil, e
		}
		return x.AddMember(ctx, q.AddMemberParams{TenantID: t.ID(), UserID: id, DisplayName: name, Roles: v.Roles})
	case "editMember":
		var v struct {
			Roles  []string
			Active bool
		}
		if !parse(r.Body, &v, 2) {
			return nil, invalid
		}
		current, e := x.MemberVersion(ctx, r.ID)
		if e = stale(r.Version, current.Version, e); e != nil {
			return nil, e
		}
		target, e := x.CheckMember(ctx, current.UserID)
		if e != nil {
			return nil, e
		}
		if slices.Contains(target.Roles, "SupplierPortal") {
			if !slices.Equal(v.Roles, target.Roles) {
				return nil, Problem("FORBIDDEN", 403)
			}
		} else if !validRoles(v.Roles) {
			return nil, invalid
		}
		if current.UserID == r.User.ID {
			return nil, Problem("SELF_CHANGE", 409)
		}
		status := "ACTIVE"
		if !v.Active {
			status = "REVOKED"
		}
		return x.EditMember(ctx, q.EditMemberParams{ID: r.ID, Version: r.Version, Roles: v.Roles, Status: status})
	case "createWarehouse", "editWarehouse":
		var v struct {
			Code, Name, Location string
			Active               bool
		}
		if !parse(r.Body, &v, 4) || !text(v.Name) || !text(v.Location) || !code.MatchString(v.Code) {
			return nil, invalid
		}
		if r.Operation == "createWarehouse" {
			return x.AddWarehouse(ctx, q.AddWarehouseParams{TenantID: t.ID(), Code: v.Code, Name: v.Name, Location: v.Location, Active: v.Active})
		}
		current, e := x.WarehouseVersion(ctx, r.ID)
		if e = stale(r.Version, current, e); e != nil {
			return nil, e
		}
		return x.EditWarehouse(ctx, q.EditWarehouseParams{ID: r.ID, Version: r.Version, Code: v.Code, Name: v.Name, Location: v.Location, Active: v.Active})
	case "createPolicy":
		var v struct {
			Name, Threshold string
			Approvers       int32
		}
		if !parse(r.Body, &v, 3) || !text(v.Name) || !positive.MatchString(v.Threshold) || v.Approvers < 1 || v.Approvers > 5 {
			return nil, invalid
		}
		threshold, e := strconv.ParseInt(v.Threshold, 10, 64)
		if e != nil {
			return nil, invalid
		}
		return x.AddPolicy(ctx, q.AddPolicyParams{TenantID: t.ID(), Name: v.Name, ThresholdVnd: threshold, Approvers: v.Approvers})
	case "activatePolicy":
		if !parse(r.Body, &struct{}{}, 0) {
			return nil, invalid
		}
		current, e := x.PolicyVersion(ctx, r.ID)
		if e = stale(r.Version, current.Version, e); e != nil {
			return nil, e
		}
		if current.Used != false {
			return nil, Problem("POLICY_USED", 409)
		}
		if e = x.DisablePolicies(ctx); e != nil {
			return nil, e
		}
		return x.ActivatePolicy(ctx, q.ActivatePolicyParams{ID: r.ID, Version: r.Version})
	}
	return nil, Problem("NOT_FOUND", 404)
}
