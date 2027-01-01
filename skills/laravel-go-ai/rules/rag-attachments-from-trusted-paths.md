---
title: Attach Files by Record, Never by a Path From the Request
impact: CRITICAL
impactDescription: Prevents users sending other users' files, or the server's own files, to the AI provider
tags: laravel-go, ai, attachments, storage, path-traversal
---

## Attach Files by Record, Never by a Path From the Request

**Impact: CRITICAL (Prevents users sending other users' files, or the server's own files, to the AI provider)**

## Why It Matters

- **The attachment helpers read whatever path they get**: "To attach a file from your default storage disk, a named storage disk, or a local path relative to your application's base path, use `ai.FromStorage`, `ai.FromDisk`, or `ai.FromPath`. Each infers the MIME type and filename from the path and reads the file lazily when the prompt runs". `FromPath` also reads absolute paths (`ai/message.go`, `resolve`)
- **The bytes go to the provider, and the model can repeat them**: a client that names another user's upload, or a server file, gets it summarized back
- **Look up the user's record, then use its stored path**: the same ownership check as a download handler
- **A stored conversation reads the file again on every later turn**: since v0.7.0, "Laravel stores a reference to each file and reads it again on later turns, so keep the files for as long as the conversation may continue." The path is read as it is then: a file written over at that path is what the next turn sends. Store each upload under a new name (never a fixed one such as `avatar.png`), and when a user deletes an upload, delete the file: "If a file has been deleted, Laravel tells the model that the attachment is no longer available and continues the conversation."
- **`ai.FromURL` is not fetched by Laravel**: the URL is passed to the provider, which may fetch it from its own network (`ai/message.go`, `resolve` returns URL attachments as they are). "The Laravel Cloud Model Gateway does not fetch remote file URLs." Still, a URL from a user is an input: allow-list the hosts you expect. On OpenAI-compatible providers, "A file that isn't an image can't be attached by URL, so `ai.FromURL` now returns an error for one"; the run fails with `*ai.UnsupportedAttachmentError`, so attach the contents from your own storage instead
- **Tested on go.laravel.com v0.7.0** (`TestRagAttachmentsFromTrustedPaths`, `TestRagAttachmentsReadAgainOnLaterTurns`, `TestFromURLNonImageOnOpenAICompatible`): Bob posted the storage path of Alice's file to the Incorrect handler, and its contents went to the model in his request; the Correct handler answered `404` for Bob's request with Alice's attachment ID and sent nothing. `ai.FromPath` with an absolute path sent that file's bytes; `ai.FromURL` passed the URL through unchanged. In a stored conversation the message row held the path, not the bytes; after the file was written over, the next turn sent the new contents, and after it was deleted, the next turn sent `[The attachment ... is no longer available.]`. A PDF `ai.FromURL` on an OpenAI-compatible provider failed with `*ai.UnsupportedAttachmentError` before any request; an image URL was sent

## Incorrect

```go
package documents

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type ExplainInput struct {
	Path string `json:"path"`
}

func (f *ExplainInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Path, rule.Required, rule.Max(255)))
}

// ❌ The client names the file, so any file on the disk is sent to the provider
func Explain(r *web.Request) *web.Response {
	in, err := r.Validate[ExplainInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := ai.Prompt("Explain this document in plain words.").
		Attach(ai.FromStorage(in.Path)).
		Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"explanation": res.Text})
}
```

## Correct

```go
package documents

import (
	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type ExplainInput struct {
	AttachmentID int64 `json:"attachment_id"`
}

func (f *ExplainInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.AttachmentID, rule.Required))
}

// ✅ The client names one of its own uploads; the path comes from the database
func Explain(r *web.Request) *web.Response {
	in, err := r.Validate[ExplainInput]()
	if err != nil {
		return web.Fail(err)
	}
	attachment, err := model.Query[models.Attachment]().
		WhereEq("id", in.AttachmentID).
		WhereEq("user_id", models.CurrentUser(r).ID).
		First(r)
	if err != nil {
		return web.Fail(err)
	}
	res, err := ai.Prompt("Explain this document in plain words.").
		Attach(ai.FromStorage(attachment.Path)).
		Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"explanation": res.Text})
}
```

The route sits behind `auth.Authenticate`. For a file in the same request, `ai.FromUpload(in.File)` attaches the upload itself; in a stored conversation, "Uploaded files are saved in the database with the message", so store a large upload first and attach it by its record.

## Why

- **An ID the user owns is a claim the database can check**; a path is not
- **The provider is outside your app**: once a file is sent, deleting it on your side does not take it back, though later turns of a stored conversation stop sending it

Reference: `<docs>/ai.md` (Attachments, Attachments in stored conversations, Laravel Cloud) · `<docs>/upgrade.md` (v0.7.0) · Internal: `tools-untrusted-content-cannot-act`, `media-queue-and-store-private`
