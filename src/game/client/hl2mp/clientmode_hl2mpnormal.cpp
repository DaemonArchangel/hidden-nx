//========= Copyright Valve Corporation, All rights reserved. ============//
//
// Purpose: Draws the normal TF2 or HL2 HUD.
//
// $Workfile:     $
// $Date:         $
// $NoKeywords: $
//=============================================================================//
#include "cbase.h"
#include "clientmode_hl2mpnormal.h"
#include "vgui_int.h"
#include "hud.h"
#include <vgui/IInput.h>
#include <vgui/IPanel.h>
#include <vgui/ISurface.h>
#include <vgui_controls/AnimationController.h>
#include "iinput.h"
#include "hl2mpclientscoreboard.h"
#include "hl2mptextwindow.h"
#include "ienginevgui.h"

// memdbgon must be the last include file in a .cpp file!!!
#include "tier0/memdbgon.h"
//-----------------------------------------------------------------------------
// Globals
//-----------------------------------------------------------------------------
vgui::HScheme g_hVGuiCombineScheme = 0;


// Instance the singleton and expose the interface to it.
IClientMode *GetClientModeNormal()
{
	static ClientModeHL2MPNormal g_ClientModeNormal;
	return &g_ClientModeNormal;
}

ClientModeHL2MPNormal* GetClientModeHL2MPNormal()
{
	Assert( dynamic_cast< ClientModeHL2MPNormal* >( GetClientModeNormal() ) );

	return static_cast< ClientModeHL2MPNormal* >( GetClientModeNormal() );
}

//-----------------------------------------------------------------------------
// Purpose: this is the viewport that contains all the hud elements
//-----------------------------------------------------------------------------
#ifdef HIDDEN
extern void CreateHiddenViewportPanels( CBaseViewport *pViewport );
extern IViewPortPanel *CreateHiddenScoreBoard( IViewPort *pViewPort );
extern IViewPortPanel *CreateHiddenSpectatorGUI( IViewPort *pViewPort );
#endif

class CHudViewport : public CBaseViewport
{
private:
	DECLARE_CLASS_SIMPLE( CHudViewport, CBaseViewport );

protected:
	virtual void ApplySchemeSettings( vgui::IScheme *pScheme )
	{
		BaseClass::ApplySchemeSettings( pScheme );

		gHUD.InitColors( pScheme );

		SetPaintBackgroundEnabled( false );
	}

	virtual IViewPortPanel *CreatePanelByName( const char *szPanelName );

#ifdef HIDDEN
	// Hidden: Source's team, loadout and radio menus.
	virtual void CreateDefaultPanels( void )
	{
		BaseClass::CreateDefaultPanels();
#if defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)
		Msg("HNX VIEWPORT Hidden-specific panels begin\n");
#endif
		CreateHiddenViewportPanels( this );
#if defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)
		Msg("HNX VIEWPORT Hidden-specific panels returned\n");
#endif
	}
#endif
};

int ClientModeHL2MPNormal::GetDeathMessageStartHeight( void )
{
	return m_pViewport->GetDeathMessageStartHeight();
}

IViewPortPanel* CHudViewport::CreatePanelByName( const char *szPanelName )
{
	IViewPortPanel* newpanel = NULL;

	if ( Q_strcmp( PANEL_SCOREBOARD, szPanelName) == 0 )
	{
#ifdef HIDDEN
		newpanel = CreateHiddenScoreBoard( this );
#else
		newpanel = new CHL2MPClientScoreBoardDialog( this );
#endif
		return newpanel;
	}
	else if ( Q_strcmp(PANEL_INFO, szPanelName) == 0 )
	{
		newpanel = new CHL2MPTextWindow( this );
		return newpanel;
	}
	else if ( Q_strcmp(PANEL_SPECGUI, szPanelName) == 0 )
	{
#ifdef HIDDEN
		newpanel = CreateHiddenSpectatorGUI( this );
#else
		newpanel = new CHL2MPSpectatorGUI( this );	
#endif
		return newpanel;
	}

	
	return BaseClass::CreatePanelByName( szPanelName ); 
}

//-----------------------------------------------------------------------------
// ClientModeHLNormal implementation
//-----------------------------------------------------------------------------
ClientModeHL2MPNormal::ClientModeHL2MPNormal()
{
#if defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)
	Msg("HNX MODE viewport construction begin\n");
#endif
	m_pViewport = new CHudViewport();
#if defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)
	Msg("HNX MODE viewport construction PASS; start begin\n");
#endif
	m_pViewport->Start( gameuifuncs, gameeventmanager );
#if defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)
	Msg("HNX MODE viewport start PASS\n");
#endif
}


//-----------------------------------------------------------------------------
// Purpose: 
//-----------------------------------------------------------------------------
ClientModeHL2MPNormal::~ClientModeHL2MPNormal()
{
}


//-----------------------------------------------------------------------------
// Purpose: 
//-----------------------------------------------------------------------------
void ClientModeHL2MPNormal::Init()
{
	BaseClass::Init();

	// Load up the combine control panel scheme
	g_hVGuiCombineScheme = vgui::scheme()->LoadSchemeFromFileEx( enginevgui->GetPanel( PANEL_CLIENTDLL ), "resource/CombinePanelScheme.res", "CombineScheme" );
	if (!g_hVGuiCombineScheme)
	{
		Warning( "Couldn't load combine panel scheme!\n" );
	}
}



